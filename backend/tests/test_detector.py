import pytest

from app.models.schemas import Platform
from app.services.detector import (
    InvalidUrlError,
    is_allowed_image_proxy_url,
    validate_and_detect_platform,
)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://www.tiktok.com/@user/video/71234567890", Platform.TIKTOK),
        ("https://vt.tiktok.com/ZS12345/", Platform.TIKTOK),
        ("https://vm.tiktok.com/ZM12345/", Platform.TIKTOK),
        ("https://www.youtube.com/watch?v=jNQXAC9IVRw", Platform.YOUTUBE),
        ("https://youtu.be/jNQXAC9IVRw", Platform.YOUTUBE),
        ("https://youtube.com/shorts/abcdef123", Platform.YOUTUBE),
        ("https://www.facebook.com/reel/123456789", Platform.FACEBOOK),
        ("https://fb.watch/abc123xyz/", Platform.FACEBOOK),
        ("https://x.com/jack/status/20", Platform.X),
        ("https://twitter.com/jack/status/20", Platform.X),
        ("https://t.co/xyz123", Platform.X),
        ("https://www.instagram.com/reel/DgpUlxaRCSn/", Platform.INSTAGRAM),
        ("https://www.instagram.com/p/C123456/", Platform.INSTAGRAM),
        ("https://instagr.am/p/C123456/", Platform.INSTAGRAM),
    ],
)
def test_detect_supported_platforms(url: str, expected: Platform) -> None:
    assert validate_and_detect_platform(url) == expected


@pytest.mark.parametrize(
    "bad_url",
    [
        "https://t.me/channel/123",
        "https://www.threads.com/@zuck/post/C123456",
        "ftp://youtube.com/watch?v=123",
        "http://127.0.0.1:8000/admin",
        "http://localhost:5173/",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/secret",
        "https://user:pass@x.com/jack/status/20",
        "https://not-tiktok.com/video/1",
    ],
)
def test_reject_unsupported_or_ssrf_urls(bad_url: str) -> None:
    with pytest.raises(InvalidUrlError):
        validate_and_detect_platform(bad_url)


def test_image_proxy_allowlist() -> None:
    assert is_allowed_image_proxy_url("https://i.ytimg.com/vi/abc/maxresdefault.jpg") is True
    assert is_allowed_image_proxy_url("https://pbs.twimg.com/media/xyz.jpg") is True
    assert is_allowed_image_proxy_url("https://scontent.cdninstagram.com/v/t51.jpg") is True
    assert is_allowed_image_proxy_url("http://127.0.0.1/secret.png") is False
    assert is_allowed_image_proxy_url("https://evil.example.com/pixel.png") is False
