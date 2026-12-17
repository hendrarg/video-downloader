import importlib.util
import shutil
import sys
from pathlib import Path

from fastapi import APIRouter

from app.models.schemas import HealthResponse, Platform

router = APIRouter(prefix="/api", tags=["health"])


def _has_gallery_dl() -> bool:
    venv_exe = Path(sys.executable).parent / ("gallery-dl.exe" if sys.platform == "win32" else "gallery-dl")
    if venv_exe.exists():
        return True
    return shutil.which("gallery-dl") is not None


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    ffmpeg_ok = shutil.which("ffmpeg") is not None
    ytdlp_ok = importlib.util.find_spec("yt_dlp") is not None
    gallerydl_ok = _has_gallery_dl()

    return HealthResponse(
        status="ok",
        ffmpeg=ffmpeg_ok,
        yt_dlp=ytdlp_ok,
        gallery_dl=gallerydl_ok,
        platforms=[
            Platform.TIKTOK,
            Platform.YOUTUBE,
            Platform.FACEBOOK,
            Platform.X,
            Platform.INSTAGRAM,
        ],
    )
