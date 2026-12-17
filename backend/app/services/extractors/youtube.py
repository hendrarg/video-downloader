import json
import re
from typing import Any, Dict, List, Optional

from app.models.schemas import AnalyzeResponse, MediaItem, MediaType, Platform
from app.services.extractors.base import BaseExtractor, ExtractionError, create_http_client
from app.services.extractors.ytdlp_helper import build_video_formats, extract_ytdlp_info


def _extract_yt_initial_data(html: str) -> Optional[Dict[str, Any]]:
    match = re.search(r"var\s+ytInitialData\s*=\s*(\{.*?\});\s*(?:</script>|var\s)", html, re.DOTALL)
    if not match:
        match = re.search(r"window\[['\"]ytInitialData['\"]\]\s*=\s*(\{.*?\});", html, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return None


def _walk_community_images(node: Any, out: List[str]) -> None:
    if isinstance(node, dict):
        if "backstageImageRenderer" in node:
            thumbs = ((node["backstageImageRenderer"].get("image") or {}).get("thumbnails")) or []
            if thumbs:
                best = max(thumbs, key=lambda t: t.get("width", 0))
                if best.get("url"):
                    out.append(best["url"])
        for v in node.values():
            _walk_community_images(v, out)
    elif isinstance(node, list):
        for item in node:
            _walk_community_images(item, out)


def parse_youtube_community_post(html: str, url: str, analysis_id: str) -> Optional[AnalyzeResponse]:
    data = _extract_yt_initial_data(html)
    if not data:
        return None

    image_urls: List[str] = []
    _walk_community_images(data, image_urls)
    deduped: List[str] = list(dict.fromkeys(image_urls))
    if not deduped:
        return None

    items = [
        MediaItem(
            index=idx,
            type=MediaType.PHOTO,
            title=f"Community image {idx + 1}",
            thumbnail_url=img_url,
            direct_url=img_url,
            ext="jpg",
        )
        for idx, img_url in enumerate(deduped)
    ]

    return AnalyzeResponse(
        analysis_id=analysis_id,
        platform=Platform.YOUTUBE,
        original_url=url,
        resolved_url=url,
        title="YouTube Community Post",
        thumbnail_url=deduped[0],
        items=items,
        warnings=[],
        source_engine="yt-community-parser",
    )


class YouTubeExtractor(BaseExtractor):
    platform = Platform.YOUTUBE

    async def analyze(self, url: str, analysis_id: str) -> AnalyzeResponse:
        if "/post/" in url or "/community" in url:
            async with create_http_client() as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    community = parse_youtube_community_post(resp.text, str(resp.url), analysis_id)
                    if community:
                        return community
            raise ExtractionError("Could not find downloadable images in this YouTube Community post.")

        info = await extract_ytdlp_info(url)
        formats = build_video_formats(info, include_audio_mp3=True)
        if not formats:
            raise ExtractionError("No downloadable video or audio streams found for this YouTube URL.")

        title = info.get("title") or "YouTube Video"
        thumbnail = info.get("thumbnail")
        video_id = info.get("id")
        if video_id and not thumbnail:
            thumbnail = f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg"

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
                    title=f"{title} (Thumbnail)",
                    thumbnail_url=thumbnail,
                    direct_url=thumbnail,
                    ext="jpg",
                )
            )

        return AnalyzeResponse(
            analysis_id=analysis_id,
            platform=Platform.YOUTUBE,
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
