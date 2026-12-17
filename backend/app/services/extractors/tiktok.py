import asyncio
import json
from typing import Any, Dict, List, Optional, Tuple

from bs4 import BeautifulSoup

from app.models.schemas import AnalyzeResponse, MediaFormat, MediaItem, MediaType, Platform
from app.services.extractors.base import (
    BaseExtractor,
    ExtractionError,
    create_http_client,
    resolve_redirects,
)
from app.services.extractors.gallerydl_helper import dump_gallery_dl_items
from app.services.extractors.ytdlp_helper import build_video_formats, extract_ytdlp_info


def _abs_tikwm_url(val: Optional[str]) -> Optional[str]:
    if not val:
        return None
    if val.startswith("/"):
        return f"https://www.tikwm.com{val}"
    return val


async def _fetch_tiktok_html(url: str) -> Tuple[Optional[str], str]:
    try:
        from curl_cffi import requests as curl_requests

        def _sync_get() -> Tuple[Optional[str], str]:
            resp = curl_requests.get(url, impersonate="chrome", allow_redirects=True, timeout=20)
            if resp.status_code == 200 and resp.text:
                return resp.text, str(resp.url)
            return None, url

        html, final_url = await asyncio.to_thread(_sync_get)
        if html:
            return html, final_url
    except Exception:
        pass

    async with create_http_client() as client:
        try:
            resp = await client.get(url)
            if resp.status_code == 200 and resp.text:
                return resp.text, str(resp.url)
        except Exception:
            pass
    return None, url


def _find_tiktok_item_struct(data: Any) -> Optional[Dict[str, Any]]:
    if isinstance(data, dict):
        if "itemInfo" in data and isinstance(data["itemInfo"], dict):
            struct = data["itemInfo"].get("itemStruct")
            if isinstance(struct, dict):
                return struct
        if "imagePost" in data and ("desc" in data or "author" in data or "id" in data):
            return data
        for val in data.values():
            found = _find_tiktok_item_struct(val)
            if found:
                return found
    elif isinstance(data, list):
        for entry in data:
            found = _find_tiktok_item_struct(entry)
            if found:
                return found
    return None


def parse_tiktok_slideshow_html(html: str, original_url: str, resolved_url: str, analysis_id: str) -> Optional[AnalyzeResponse]:
    soup = BeautifulSoup(html, "lxml")
    script = soup.find("script", id="__UNIVERSAL_DATA_FOR_REHYDRATION__")
    if not script or not script.string:
        return None

    try:
        payload = json.loads(script.string)
    except json.JSONDecodeError:
        return None

    item_struct = _find_tiktok_item_struct(payload)
    if not item_struct:
        return None

    image_post = item_struct.get("imagePost")
    if not isinstance(image_post, dict):
        return None

    raw_images = image_post.get("images") or []
    photo_urls: List[str] = []
    for img in raw_images:
        url_list = ((img.get("imageURL") or {}).get("urlList")) or []
        if url_list:
            photo_urls.append(url_list[0])

    if not photo_urls:
        return None

    author_obj = item_struct.get("author") or {}
    author = author_obj.get("nickname") or author_obj.get("uniqueId")
    author_avatar = author_obj.get("avatarThumb")
    caption = item_struct.get("desc") or "TikTok Photo Slideshow"

    items: List[MediaItem] = [
        MediaItem(
            index=idx,
            type=MediaType.PHOTO,
            title=f"Slide {idx + 1}",
            thumbnail_url=img_url,
            direct_url=img_url,
            ext="jpg",
        )
        for idx, img_url in enumerate(photo_urls)
    ]

    music = item_struct.get("music") or {}
    music_url = music.get("playUrl")
    if music_url:
        items.append(
            MediaItem(
                index=len(items),
                type=MediaType.AUDIO,
                title=music.get("title") or "TikTok Sound",
                direct_url=music_url,
                ext="mp3",
                formats=[
                    MediaFormat(
                        format_id="direct-audio",
                        label="Slideshow Sound (MP3)",
                        ext="mp3",
                        has_video=False,
                        has_audio=True,
                        is_audio_only=True,
                        direct_url=music_url,
                    )
                ],
            )
        )

    return AnalyzeResponse(
        analysis_id=analysis_id,
        platform=Platform.TIKTOK,
        original_url=original_url,
        resolved_url=resolved_url,
        title=caption[:100],
        author=author,
        author_avatar=author_avatar,
        caption=caption,
        thumbnail_url=photo_urls[0],
        items=items,
        warnings=[],
        source_engine="tiktok-rehydration",
    )


def parse_tikwm_response(
    payload: Dict[str, Any], original_url: str, resolved_url: str, analysis_id: str
) -> Optional[AnalyzeResponse]:
    if payload.get("code") != 0:
        return None
    data = payload.get("data")
    if not isinstance(data, dict):
        return None

    author_obj = data.get("author") or {}
    author = author_obj.get("nickname") or author_obj.get("unique_id")
    author_avatar = _abs_tikwm_url(author_obj.get("avatar"))
    caption = data.get("title") or data.get("content_desc") or "TikTok Post"
    cover_url = _abs_tikwm_url(data.get("origin_cover") or data.get("cover"))
    music_url = _abs_tikwm_url(data.get("music"))

    raw_images = data.get("images") or []
    if isinstance(raw_images, list) and raw_images:
        items: List[MediaItem] = [
            MediaItem(
                index=idx,
                type=MediaType.PHOTO,
                title=f"Slide {idx + 1}",
                thumbnail_url=_abs_tikwm_url(img_url),
                direct_url=_abs_tikwm_url(img_url),
                ext="jpg",
            )
            for idx, img_url in enumerate(raw_images)
            if isinstance(img_url, str) and img_url
        ]
        if not items:
            return None
        if music_url:
            music_info = data.get("music_info") or {}
            items.append(
                MediaItem(
                    index=len(items),
                    type=MediaType.AUDIO,
                    title=music_info.get("title") or "TikTok Sound",
                    direct_url=music_url,
                    ext="mp3",
                    formats=[
                        MediaFormat(
                            format_id="direct-audio",
                            label="Slideshow Sound (MP3)",
                            ext="mp3",
                            has_video=False,
                            has_audio=True,
                            is_audio_only=True,
                            direct_url=music_url,
                        )
                    ],
                )
            )
        return AnalyzeResponse(
            analysis_id=analysis_id,
            platform=Platform.TIKTOK,
            original_url=original_url,
            resolved_url=resolved_url,
            title=caption[:100],
            author=author,
            author_avatar=author_avatar,
            caption=caption,
            thumbnail_url=items[0].thumbnail_url or cover_url,
            items=items,
            warnings=[],
            source_engine="tikwm",
        )

    hd_url = _abs_tikwm_url(data.get("hdplay"))
    sd_url = _abs_tikwm_url(data.get("play"))
    formats: List[MediaFormat] = []

    if hd_url:
        formats.append(
            MediaFormat(
                format_id="tikwm-hd",
                label="HD MP4 (No Watermark)",
                ext="mp4",
                resolution="HD",
                filesize_bytes=data.get("hd_size"),
                has_video=True,
                has_audio=True,
                is_audio_only=False,
                direct_url=hd_url,
            )
        )
    if sd_url and sd_url != hd_url:
        formats.append(
            MediaFormat(
                format_id="tikwm-sd",
                label="SD MP4 (No Watermark)",
                ext="mp4",
                resolution="SD",
                filesize_bytes=data.get("size"),
                has_video=True,
                has_audio=True,
                is_audio_only=False,
                direct_url=sd_url,
            )
        )
    if music_url:
        formats.append(
            MediaFormat(
                format_id="audio:mp3",
                label="Audio Only (MP3)",
                ext="mp3",
                resolution="MP3",
                has_video=False,
                has_audio=True,
                is_audio_only=True,
                direct_url=music_url,
            )
        )

    if not formats or not any(f.has_video for f in formats):
        return None

    items = [
        MediaItem(
            index=0,
            type=MediaType.VIDEO,
            title=caption[:100],
            thumbnail_url=cover_url,
            direct_url=hd_url or sd_url,
            ext="mp4",
            duration_sec=data.get("duration"),
            formats=formats,
        )
    ]
    if cover_url:
        items.append(
            MediaItem(
                index=1,
                type=MediaType.PHOTO,
                title="Cover Image",
                thumbnail_url=cover_url,
                direct_url=cover_url,
                ext="jpg",
            )
        )

    return AnalyzeResponse(
        analysis_id=analysis_id,
        platform=Platform.TIKTOK,
        original_url=original_url,
        resolved_url=resolved_url,
        title=caption[:100],
        author=author,
        author_avatar=author_avatar,
        caption=caption,
        thumbnail_url=cover_url,
        items=items,
        warnings=[],
        source_engine="tikwm",
    )


async def _try_slideshow_extract(original_url: str, resolved_url: str, analysis_id: str) -> Optional[AnalyzeResponse]:
    html, final_url = await _fetch_tiktok_html(resolved_url)
    if html:
        parsed = parse_tiktok_slideshow_html(html, original_url, final_url, analysis_id)
        if parsed:
            return parsed

    gdl_items = await dump_gallery_dl_items(resolved_url)
    photo_items = [
        MediaItem(
            index=idx,
            type=MediaType.PHOTO,
            title=f"Slide {idx + 1}",
            thumbnail_url=entry["url"],
            direct_url=entry["url"],
            ext=entry["meta"].get("extension") or "jpg",
        )
        for idx, entry in enumerate(gdl_items)
    ]
    if photo_items:
        return AnalyzeResponse(
            analysis_id=analysis_id,
            platform=Platform.TIKTOK,
            original_url=original_url,
            resolved_url=resolved_url,
            title="TikTok Photo Slideshow",
            thumbnail_url=photo_items[0].thumbnail_url,
            items=photo_items,
            warnings=[],
            source_engine="gallery-dl",
        )
    return None


async def _try_tikwm_extract(original_url: str, resolved_url: str, analysis_id: str) -> Optional[AnalyzeResponse]:
    async with create_http_client(timeout=20.0) as client:
        try:
            resp = await client.get(
                "https://www.tikwm.com/api/",
                params={"url": resolved_url, "hd": 1},
            )
            if resp.status_code == 200:
                return parse_tikwm_response(resp.json(), original_url, resolved_url, analysis_id)
        except Exception:
            pass
    return None


class TikTokExtractor(BaseExtractor):
    platform = Platform.TIKTOK

    async def analyze(self, url: str, analysis_id: str) -> AnalyzeResponse:
        resolved_url = await resolve_redirects(url)

        if "/photo/" in resolved_url:
            slideshow = await _try_slideshow_extract(url, resolved_url, analysis_id)
            if slideshow:
                return slideshow
            tikwm = await _try_tikwm_extract(url, resolved_url, analysis_id)
            if tikwm:
                return tikwm

        try:
            info = await extract_ytdlp_info(resolved_url)
            formats = build_video_formats(info, include_audio_mp3=True)
            has_video = any(f.has_video for f in formats)
            if has_video:
                title = info.get("title") or "TikTok Video"
                thumbnail = info.get("thumbnail")
                items: List[MediaItem] = [
                    MediaItem(
                        index=0,
                        type=MediaType.VIDEO,
                        title=title,
                        thumbnail_url=thumbnail,
                        ext="mp4",
                        width=info.get("width"),
                        height=info.get("height"),
                        duration_sec=info.get("duration"),
                        formats=formats,
                    )
                ]
                if thumbnail:
                    items.append(
                        MediaItem(
                            index=1,
                            type=MediaType.PHOTO,
                            title="Cover Image",
                            thumbnail_url=thumbnail,
                            direct_url=thumbnail,
                            ext="jpg",
                        )
                    )
                return AnalyzeResponse(
                    analysis_id=analysis_id,
                    platform=Platform.TIKTOK,
                    original_url=url,
                    resolved_url=info.get("webpage_url") or resolved_url,
                    title=title,
                    author=info.get("uploader") or info.get("creator"),
                    caption=info.get("description"),
                    thumbnail_url=thumbnail,
                    items=items,
                    warnings=[],
                    source_engine="yt-dlp",
                )

            slideshow = await _try_slideshow_extract(url, resolved_url, analysis_id)
            if slideshow:
                return slideshow

            tikwm = await _try_tikwm_extract(url, resolved_url, analysis_id)
            if tikwm:
                return tikwm

            if formats:
                title = info.get("title") or "TikTok Audio"
                thumbnail = info.get("thumbnail")
                return AnalyzeResponse(
                    analysis_id=analysis_id,
                    platform=Platform.TIKTOK,
                    original_url=url,
                    resolved_url=info.get("webpage_url") or resolved_url,
                    title=title,
                    author=info.get("uploader") or info.get("creator"),
                    caption=info.get("description"),
                    thumbnail_url=thumbnail,
                    items=[
                        MediaItem(
                            index=0,
                            type=MediaType.AUDIO,
                            title=title,
                            thumbnail_url=thumbnail,
                            ext="mp3",
                            duration_sec=info.get("duration"),
                            formats=formats,
                        )
                    ],
                    warnings=["Postingan ini hanya memiliki stream audio yang dapat diakses secara publik."],
                    source_engine="yt-dlp",
                )
        except ExtractionError:
            slideshow = await _try_slideshow_extract(url, resolved_url, analysis_id)
            if slideshow:
                return slideshow
            tikwm = await _try_tikwm_extract(url, resolved_url, analysis_id)
            if tikwm:
                return tikwm
            raise

        raise ExtractionError("Could not extract media from this TikTok URL.")
