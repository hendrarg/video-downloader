import re
from abc import ABC, abstractmethod
from urllib.parse import urlparse

import httpx

from app.models.schemas import AnalyzeResponse, Platform
from app.services.detector import assert_public_hostname, validate_and_detect_platform

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


class ExtractionError(Exception):
    """Raised when a public post cannot be extracted or requires authentication."""


def create_http_client(timeout: float = 20.0) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(timeout),
        follow_redirects=True,
        headers={
            "User-Agent": DEFAULT_USER_AGENT,
            "Accept-Language": "en-US,en;q=0.9",
        },
    )


async def resolve_redirects(url: str, validate_platform: bool = True) -> str:
    async with create_http_client(timeout=15.0) as client:
        try:
            resp = await client.head(url)
            if resp.status_code in {403, 405}:
                resp = await client.get(url)
        except httpx.HTTPError:
            return url

        final_url = str(resp.url)
        parsed = urlparse(final_url)
        if parsed.hostname:
            assert_public_hostname(parsed.hostname)
        if validate_platform:
            validate_and_detect_platform(final_url)
        return final_url


def sanitize_filename(name: str, fallback: str = "media", max_len: int = 80) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", name or "").strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        cleaned = fallback
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip(" ._")
    return cleaned or fallback


class BaseExtractor(ABC):
    platform: Platform

    @abstractmethod
    async def analyze(self, url: str, analysis_id: str) -> AnalyzeResponse:
        raise NotImplementedError
