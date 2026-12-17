import ipaddress
import socket
from typing import Dict, Tuple
from urllib.parse import urlparse

from app.models.schemas import Platform

PLATFORM_DOMAINS: Dict[Platform, Tuple[str, ...]] = {
    Platform.TIKTOK: (
        "tiktok.com",
        "vm.tiktok.com",
        "vt.tiktok.com",
    ),
    Platform.YOUTUBE: (
        "youtube.com",
        "youtu.be",
        "music.youtube.com",
    ),
    Platform.FACEBOOK: (
        "facebook.com",
        "fb.watch",
        "fb.com",
    ),
    Platform.X: (
        "x.com",
        "twitter.com",
        "t.co",
    ),
    Platform.INSTAGRAM: (
        "instagram.com",
        "instagr.am",
    ),
}

ALLOWED_IMAGE_CDN_SUFFIXES: Tuple[str, ...] = (
    "ytimg.com",
    "ggpht.com",
    "googleusercontent.com",
    "tiktokcdn.com",
    "tiktokcdn-us.com",
    "tiktokcdn-eu.com",
    "tikwm.com",
    "muscdn.com",
    "ibytedtos.com",
    "twimg.com",
    "fxtwitter.com",
    "fbcdn.net",
    "fbsbx.com",
    "cdninstagram.com",
    "scontent.cdninstagram.com",
)


class InvalidUrlError(ValueError):
    """Raised when a URL is malformed, unsupported, or violates SSRF protections."""


def _is_forbidden_ip(host: str) -> bool:
    cleaned = host.strip("[]")
    if cleaned.lower() in {"localhost", "localhost.localdomain"} or cleaned.lower().endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(cleaned)
        return (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        )
    except ValueError:
        return False


def assert_public_hostname(host: str, resolve_dns: bool = False) -> None:
    if not host:
        raise InvalidUrlError("URL host is missing.")
    if _is_forbidden_ip(host):
        raise InvalidUrlError("Local or private network addresses are not allowed.")
    if resolve_dns:
        try:
            infos = socket.getaddrinfo(host, None)
            for info in infos:
                addr = info[4][0]
                if _is_forbidden_ip(addr):
                    raise InvalidUrlError("Resolved host points to a private or local network.")
        except socket.gaierror:
            # Allow extraction layer to handle transient DNS errors cleanly.
            pass


def _matches_domain(hostname: str, base_domain: str) -> bool:
    h = hostname.lower().rstrip(".")
    return h == base_domain or h.endswith(f".{base_domain}")


def validate_and_detect_platform(url: str) -> Platform:
    raw = url.strip()
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"}:
        raise InvalidUrlError("URL must start with http:// or https://.")
    if parsed.username or parsed.password:
        raise InvalidUrlError("URLs containing embedded credentials are not supported.")

    host = (parsed.hostname or "").lower().rstrip(".")
    assert_public_hostname(host)

    for platform, domains in PLATFORM_DOMAINS.items():
        if any(_matches_domain(host, domain) for domain in domains):
            return platform

    raise InvalidUrlError(
        "Unsupported platform URL. Supported platforms: TikTok, YouTube, Facebook, X, Instagram."
    )


def is_allowed_image_proxy_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
    except Exception:
        return False
    if parsed.scheme not in {"http", "https"}:
        return False
    if parsed.username or parsed.password:
        return False
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host or _is_forbidden_ip(host):
        return False
    return any(_matches_domain(host, suffix) for suffix in ALLOWED_IMAGE_CDN_SUFFIXES)
