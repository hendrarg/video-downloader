from typing import List, Optional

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


def parse_facebook_opengraph(html: str, original_url: str, resolved_url: str, analysis_id: str) -> Optional[AnalyzeResponse]:
    soup = BeautifulSoup(html, "lxml")

    def _meta(prop: str) -> Optional[str]:
        tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
        if tag and tag.get("content"):
            return str(tag["content"]).strip()
        return None

    title = _meta("og:title") or "Facebook Post"
    description = _meta("og:description")
    og_video = _meta("og:video:secure_url") or _meta("og:video")
    og_image = _meta("og:image")

    items: List[MediaItem] = []
    if og_video:
        items.append(
            MediaItem(
                index=0,
                type=MediaType.VIDEO,
                title=title,
                thumbnail_url=og_image,
                direct_url=og_video,
                ext="mp4",
                formats=[
                    MediaFormat(
                        format_id="og-video",
                        label="Public MP4",
                        ext="mp4",
                        has_video=True,
                        has_audio=True,
                        direct_url=og_video,
                    )
                ],
            )
        )
    if og_image and "static.xx.fbcdn.net" not in og_image:
        items.append(
            MediaItem(
                index=len(items),
                type=MediaType.PHOTO,
                title=f"{title} (Photo)",
                thumbnail_url=og_image,
                direct_url=og_image,
                ext="jpg",
            )
        )

    if not items:
        return None

    return AnalyzeResponse(
        analysis_id=analysis_id,
        platform=Platform.FACEBOOK,
        original_url=original_url,
        resolved_url=resolved_url,
        title=title,
        caption=description,
        thumbnail_url=og_image,
        items=items,
        warnings=[],
        source_engine="facebook-og",
    )


class FacebookExtractor(BaseExtractor):
    platform = Platform.FACEBOOK

    async def analyze(self, url: str, analysis_id: str) -> AnalyzeResponse:
        resolved_url = await resolve_redirects(url)

        try:
            info = await extract_ytdlp_info(resolved_url)
            formats = build_video_formats(info, include_audio_mp3=True)
            if formats:
                title = info.get("title") or "Facebook Video"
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
                            title="Thumbnail",
                            thumbnail_url=thumbnail,
                            direct_url=thumbnail,
                            ext="jpg",
                        )
                    )
                return AnalyzeResponse(
                    analysis_id=analysis_id,
                    platform=Platform.FACEBOOK,
                    original_url=url,
                    resolved_url=info.get("webpage_url") or resolved_url,
                    title=title,
                    author=info.get("uploader"),
                    caption=info.get("description"),
                    thumbnail_url=thumbnail,
                    items=items,
                    warnings=[],
                    source_engine="yt-dlp",
                )
        except ExtractionError as ytdlp_err:
            last_error = str(ytdlp_err)
        else:
            last_error = ""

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
                platform=Platform.FACEBOOK,
                original_url=url,
                resolved_url=resolved_url,
                title="Facebook Post",
                thumbnail_url=items[0].thumbnail_url,
                items=items,
                warnings=[],
                source_engine="gallery-dl",
            )

        async with create_http_client() as client:
            resp = await client.get(resolved_url)
            if resp.status_code == 200:
                og_parsed = parse_facebook_opengraph(resp.text, url, str(resp.url), analysis_id)
                if og_parsed:
                    return og_parsed

        raise ExtractionError(
            last_error
            or "This Facebook post could not be extracted publicly. It may be private or restricted behind a login wall."
        )
