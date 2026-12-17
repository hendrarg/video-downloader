from typing import Dict

from app.models.schemas import Platform
from app.services.extractors.base import BaseExtractor, ExtractionError
from app.services.extractors.facebook import FacebookExtractor
from app.services.extractors.instagram import InstagramExtractor
from app.services.extractors.tiktok import TikTokExtractor
from app.services.extractors.x import XExtractor
from app.services.extractors.youtube import YouTubeExtractor

_EXTRACTORS: Dict[Platform, BaseExtractor] = {
    Platform.YOUTUBE: YouTubeExtractor(),
    Platform.TIKTOK: TikTokExtractor(),
    Platform.X: XExtractor(),
    Platform.FACEBOOK: FacebookExtractor(),
    Platform.INSTAGRAM: InstagramExtractor(),
}


def get_extractor(platform: Platform) -> BaseExtractor:
    extractor = _EXTRACTORS.get(platform)
    if not extractor:
        raise ExtractionError(f"Unsupported platform: {platform.value}")
    return extractor


__all__ = ["BaseExtractor", "ExtractionError", "get_extractor"]
