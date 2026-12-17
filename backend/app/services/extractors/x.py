import re
from typing import Any, Dict, List, Optional

from app.models.schemas import AnalyzeResponse, MediaFormat, MediaItem, MediaType, Platform
from app.services.extractors.base import (
    BaseExtractor,
    ExtractionError,
    create_http_client,
    resolve_redirects,
)
from app.services.extractors.gallerydl_helper import dump_gallery_dl_items
from app.services.extractors.ytdlp_helper import build_video_formats, extract_ytdlp_info


def extract_tweet_id(url: str) -> Optional[str]:
    match = re.search(r"/status(?:es)?/(\d+)", url)
    return match.group(1) if match else None


def parse_fxtwitter_response(
    payload: Dict[str, Any], original_url: str, resolved_url: str, analysis_id: str
) -> Optional[AnalyzeResponse]:
    tweet = payload.get("tweet")
    if not isinstance(tweet, dict):
        return None

    media = tweet.get("media") or {}
    items: List[MediaItem] = []

    raw_videos = media.get("videos") or []
    for vid in raw_videos:
        vid_url = vid.get("url")
        if not vid_url:
            continue

        formats: List[MediaFormat] = []
        variants = vid.get("variants") or []
        mp4_variants = [v for v in variants if v.get("content_type") == "video/mp4" and v.get("url")]
        mp4_variants.sort(key=lambda v: int(v.get("bitrate") or 0), reverse=True)

        for idx, var in enumerate(mp4_variants):
            bitrate = var.get("bitrate")
            kbps = f"{int(bitrate) // 1000} kbps" if bitrate else f"Stream {idx + 1}"
            formats.append(
                MediaFormat(
                    format_id=f"fx-{idx}",
                    label=f"MP4 ({kbps})",
                    ext="mp4",
                    resolution=kbps,
                    has_video=True,
                    has_audio=vid.get("type") != "gif",
                    is_audio_only=False,
                    direct_url=var["url"],
                )
            )

        if not formats:
            formats.append(
                MediaFormat(
                    format_id="fx-best",
                    label="Best Quality MP4",
                    ext="mp4",
                    has_video=True,
                    has_audio=vid.get("type") != "gif",
                    is_audio_only=False,
                    direct_url=vid_url,
                )
            )

        if vid.get("type") != "gif":
            formats.append(
                MediaFormat(
                    format_id="audio:mp3",
                    label="Audio Only (MP3)",
                    ext="mp3",
                    resolution="192 kbps",
                    has_video=False,
                    has_audio=True,
                    is_audio_only=True,
                )
            )

        items.append(
            MediaItem(
                index=len(items),
                type=MediaType.VIDEO,
                title=f"X {'GIF' if vid.get('type') == 'gif' else 'Video'} {len(items) + 1}",
                thumbnail_url=vid.get("thumbnail_url"),
                direct_url=vid_url,
                ext="mp4",
                width=vid.get("width"),
                height=vid.get("height"),
                duration_sec=vid.get("duration"),
                formats=formats,
            )
        )

    raw_photos = media.get("photos") or []
    for photo in raw_photos:
        p_url = photo.get("url")
        if not p_url:
            continue
        items.append(
            MediaItem(
                index=len(items),
                type=MediaType.PHOTO,
                title=f"Photo {len(items) + 1}",
                thumbnail_url=p_url,
                direct_url=p_url,
                ext="jpg",
                width=photo.get("width"),
                height=photo.get("height"),
            )
        )

    if not items:
        return None

    author_obj = tweet.get("author") or {}
    author = author_obj.get("name") or author_obj.get("screen_name")
    caption = tweet.get("text") or ""
    title = (caption[:90] + "...") if len(caption) > 90 else (caption or f"Post by @{author_obj.get('screen_name', 'x')}")

    return AnalyzeResponse(
        analysis_id=analysis_id,
        platform=Platform.X,
        original_url=original_url,
        resolved_url=tweet.get("url") or resolved_url,
        title=title,
        author=author,
        author_avatar=author_obj.get("avatar_url"),
        caption=caption,
        thumbnail_url=items[0].thumbnail_url,
        items=items,
        warnings=[],
        source_engine="fxtwitter",
    )


class XExtractor(BaseExtractor):
    platform = Platform.X

    async def analyze(self, url: str, analysis_id: str) -> AnalyzeResponse:
        resolved_url = await resolve_redirects(url)
        tweet_id = extract_tweet_id(resolved_url)

        if tweet_id:
            async with create_http_client() as client:
                try:
                    resp = await client.get(f"https://api.fxtwitter.com/status/{tweet_id}")
                    if resp.status_code == 200:
                        parsed = parse_fxtwitter_response(resp.json(), url, resolved_url, analysis_id)
                        if parsed:
                            return parsed
                except Exception:
                    pass

        try:
            info = await extract_ytdlp_info(resolved_url)
            formats = build_video_formats(info, include_audio_mp3=True)
            if formats:
                title = info.get("title") or "X Video"
                thumbnail = info.get("thumbnail")
                return AnalyzeResponse(
                    analysis_id=analysis_id,
                    platform=Platform.X,
                    original_url=url,
                    resolved_url=info.get("webpage_url") or resolved_url,
                    title=title,
                    author=info.get("uploader"),
                    caption=info.get("description"),
                    thumbnail_url=thumbnail,
                    items=[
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
                    ],
                    warnings=[],
                    source_engine="yt-dlp",
                )
        except ExtractionError:
            pass

        gdl_items = await dump_gallery_dl_items(resolved_url)
        if gdl_items:
            items = [
                MediaItem(
                    index=idx,
                    type=MediaType.PHOTO,
                    title=f"Photo {idx + 1}",
                    thumbnail_url=entry["url"],
                    direct_url=entry["url"],
                    ext=entry["meta"].get("extension") or "jpg",
                )
                for idx, entry in enumerate(gdl_items)
            ]
            return AnalyzeResponse(
                analysis_id=analysis_id,
                platform=Platform.X,
                original_url=url,
                resolved_url=resolved_url,
                title="X Media Post",
                thumbnail_url=items[0].thumbnail_url,
                items=items,
                warnings=[],
                source_engine="gallery-dl",
            )

        raise ExtractionError("Could not find public video or photo media in this X post.")
