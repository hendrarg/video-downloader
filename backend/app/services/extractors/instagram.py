import asyncio
import json
from typing import Any, Dict, List, Optional, Tuple

from bs4 import BeautifulSoup

from app.models.schemas import AnalyzeResponse, MediaFormat, MediaItem, MediaType, Platform
from app.services.extractors.base import BaseExtractor, ExtractionError, create_http_client
from app.services.extractors.gallerydl_helper import dump_gallery_dl_items
from app.services.extractors.ytdlp_helper import build_video_formats, extract_ytdlp_info


async def _fetch_instagram_html(url: str) -> Tuple[Optional[str], str]:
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


def _pick_best_candidate(image_versions2: Dict[str, Any]) -> Tuple[Optional[str], Optional[int], Optional[int]]:
    candidates = image_versions2.get("candidates") or []
    if not candidates:
        return None, None, None
    best = max(candidates, key=lambda c: int(c.get("width") or 0) * int(c.get("height") or 0))
    return best.get("url"), best.get("width"), best.get("height")


def _pick_best_video(video_versions: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not video_versions:
        return None
    return max(video_versions, key=lambda v: (int(v.get("width") or 0) * int(v.get("height") or 0), int(v.get("type") or 0)))


def _find_instagram_media_node(node: Any) -> Optional[Dict[str, Any]]:
    if isinstance(node, dict):
        for key in ("xdt_shortcode_media", "shortcode_media"):
            if key in node and isinstance(node[key], dict):
                return node[key]
        if any(k in node for k in ("carousel_media", "video_versions", "image_versions2")) and (
            "user" in node or "caption" in node or "pk" in node or "code" in node
        ):
            return node
        for val in node.values():
            found = _find_instagram_media_node(val)
            if found:
                return found
    elif isinstance(node, list):
        for entry in node:
            found = _find_instagram_media_node(entry)
            if found:
                return found
    return None


def _media_item_from_node(raw: Dict[str, Any], idx: int) -> Optional[MediaItem]:
    if raw.get("is_video") and raw.get("video_url"):
        vid_url = raw["video_url"]
        thumb = raw.get("display_url")
        dims = raw.get("dimensions") or {}
        return MediaItem(
            index=idx,
            type=MediaType.VIDEO,
            title=f"Instagram Video {idx + 1}",
            thumbnail_url=thumb,
            direct_url=vid_url,
            ext="mp4",
            width=dims.get("width"),
            height=dims.get("height"),
            formats=[
                MediaFormat(
                    format_id=f"ig-vid-{idx}",
                    label="MP4 Video",
                    ext="mp4",
                    has_video=True,
                    has_audio=True,
                    direct_url=vid_url,
                )
            ],
        )

    if raw.get("display_url"):
        dims = raw.get("dimensions") or {}
        return MediaItem(
            index=idx,
            type=MediaType.PHOTO,
            title=f"Instagram Photo {idx + 1}",
            thumbnail_url=raw["display_url"],
            direct_url=raw["display_url"],
            ext="jpg",
            width=dims.get("width"),
            height=dims.get("height"),
        )

    video_versions = raw.get("video_versions") or []
    img_url, width, height = _pick_best_candidate(raw.get("image_versions2") or {})
    if video_versions:
        best_vid = _pick_best_video(video_versions)
        vid_url = best_vid.get("url") if best_vid else None
        if vid_url:
            return MediaItem(
                index=idx,
                type=MediaType.VIDEO,
                title=f"Instagram Video {idx + 1}",
                thumbnail_url=img_url,
                direct_url=vid_url,
                ext="mp4",
                width=best_vid.get("width") or width,
                height=best_vid.get("height") or height,
                formats=[
                    MediaFormat(
                        format_id=f"ig-vid-{idx}",
                        label="MP4 Video",
                        ext="mp4",
                        resolution=f"{best_vid['height']}p" if best_vid.get("height") else None,
                        has_video=True,
                        has_audio=True,
                        direct_url=vid_url,
                    )
                ],
            )

    if img_url:
        return MediaItem(
            index=idx,
            type=MediaType.PHOTO,
            title=f"Instagram Photo {idx + 1}",
            thumbnail_url=img_url,
            direct_url=img_url,
            ext="jpg",
            width=width,
            height=height,
        )

    return None


def parse_instagram_html(html: str, original_url: str, resolved_url: str, analysis_id: str) -> Optional[AnalyzeResponse]:
    soup = BeautifulSoup(html, "lxml")

    for script in soup.find_all("script", attrs={"type": "application/json"}):
        if not script.string:
            continue
        try:
            data = json.loads(script.string)
        except json.JSONDecodeError:
            continue

        post = _find_instagram_media_node(data)
        if not post:
            continue

        items: List[MediaItem] = []
        sidecar = (post.get("edge_sidecar_to_children") or {}).get("edges")
        carousel = post.get("carousel_media")

        if isinstance(sidecar, list) and sidecar:
            for edge in sidecar:
                node = edge.get("node") if isinstance(edge, dict) else None
                if isinstance(node, dict):
                    item = _media_item_from_node(node, len(items))
                    if item:
                        items.append(item)
        elif isinstance(carousel, list) and carousel:
            for entry in carousel:
                if isinstance(entry, dict):
                    item = _media_item_from_node(entry, len(items))
                    if item:
                        items.append(item)
        else:
            single = _media_item_from_node(post, 0)
            if single:
                items.append(single)

        if not items:
            continue

        owner = post.get("owner") or post.get("user") or {}
        author = owner.get("username") or owner.get("full_name")
        caption_obj = post.get("caption")
        caption = caption_obj.get("text") if isinstance(caption_obj, dict) else (caption_obj if isinstance(caption_obj, str) else None)
        if not caption:
            caption_edges = (post.get("edge_media_to_caption") or {}).get("edges") or []
            if caption_edges and isinstance(caption_edges[0], dict):
                caption = (caption_edges[0].get("node") or {}).get("text")

        return AnalyzeResponse(
            analysis_id=analysis_id,
            platform=Platform.INSTAGRAM,
            original_url=original_url,
            resolved_url=resolved_url,
            title=(caption[:90] if caption else f"Instagram post by @{author or 'user'}"),
            author=author,
            author_avatar=owner.get("profile_pic_url"),
            caption=caption,
            thumbnail_url=items[0].thumbnail_url,
            items=items,
            warnings=[],
            source_engine="instagram-ssr",
        )

    def _meta(prop: str) -> Optional[str]:
        tag = soup.find("meta", attrs={"property": prop})
        return str(tag["content"]).strip() if tag and tag.get("content") else None

    og_video = _meta("og:video:secure_url") or _meta("og:video")
    og_image = _meta("og:image")
    if og_video or og_image:
        items = []
        if og_video:
            items.append(
                MediaItem(
                    index=0,
                    type=MediaType.VIDEO,
                    title="Instagram Video",
                    thumbnail_url=og_image,
                    direct_url=og_video,
                    ext="mp4",
                    formats=[
                        MediaFormat(
                            format_id="ig-og-video",
                            label="MP4 Video",
                            ext="mp4",
                            has_video=True,
                            has_audio=True,
                            direct_url=og_video,
                        )
                    ],
                )
            )
        if og_image:
            items.append(
                MediaItem(
                    index=len(items),
                    type=MediaType.PHOTO,
                    title="Instagram Photo",
                    thumbnail_url=og_image,
                    direct_url=og_image,
                    ext="jpg",
                )
            )
        return AnalyzeResponse(
            analysis_id=analysis_id,
            platform=Platform.INSTAGRAM,
            original_url=original_url,
            resolved_url=resolved_url,
            title=_meta("og:title") or "Instagram Post",
            caption=_meta("og:description"),
            thumbnail_url=og_image,
            items=items,
            warnings=[],
            source_engine="instagram-og",
        )

    return None


class InstagramExtractor(BaseExtractor):
    platform = Platform.INSTAGRAM

    async def analyze(self, url: str, analysis_id: str) -> AnalyzeResponse:
        try:
            info = await extract_ytdlp_info(url)
            formats = build_video_formats(info, include_audio_mp3=True)
            if any(f.has_video for f in formats):
                title = info.get("title") or "Instagram Video"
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
                    platform=Platform.INSTAGRAM,
                    original_url=url,
                    resolved_url=info.get("webpage_url") or url,
                    title=title,
                    author=info.get("uploader") or info.get("channel"),
                    caption=info.get("description"),
                    thumbnail_url=thumbnail,
                    items=items,
                    warnings=[],
                    source_engine="yt-dlp",
                )
        except ExtractionError:
            pass

        html, final_url = await _fetch_instagram_html(url)
        if html:
            parsed = parse_instagram_html(html, url, final_url, analysis_id)
            if parsed:
                return parsed

        gdl_items = await dump_gallery_dl_items(url)
        if gdl_items:
            items = [
                MediaItem(
                    index=idx,
                    type=MediaType.VIDEO if (entry["meta"].get("extension") in {"mp4", "mov"}) else MediaType.PHOTO,
                    title=f"Instagram Media {idx + 1}",
                    thumbnail_url=entry["url"],
                    direct_url=entry["url"],
                    ext=entry["meta"].get("extension") or "jpg",
                )
                for idx, entry in enumerate(gdl_items)
            ]
            return AnalyzeResponse(
                analysis_id=analysis_id,
                platform=Platform.INSTAGRAM,
                original_url=url,
                resolved_url=final_url,
                title="Instagram Post",
                thumbnail_url=items[0].thumbnail_url,
                items=items,
                warnings=[],
                source_engine="gallery-dl",
            )

        raise ExtractionError(
            "Could not extract media from this Instagram post. It may be private, age-restricted, or require login."
        )
