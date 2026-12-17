from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class Platform(str, Enum):
    TIKTOK = "tiktok"
    YOUTUBE = "youtube"
    FACEBOOK = "facebook"
    X = "x"
    INSTAGRAM = "instagram"


class MediaType(str, Enum):
    VIDEO = "video"
    PHOTO = "photo"
    AUDIO = "audio"


class JobStatus(str, Enum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class MediaFormat(BaseModel):
    format_id: str
    label: str
    ext: str
    resolution: Optional[str] = None
    filesize_bytes: Optional[int] = None
    has_video: bool = True
    has_audio: bool = True
    is_audio_only: bool = False
    direct_url: Optional[str] = None


class MediaItem(BaseModel):
    index: int
    type: MediaType
    title: Optional[str] = None
    thumbnail_url: Optional[str] = None
    direct_url: Optional[str] = None
    ext: str
    width: Optional[int] = None
    height: Optional[int] = None
    duration_sec: Optional[float] = None
    formats: List[MediaFormat] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=2048)


class AnalyzeResponse(BaseModel):
    analysis_id: str
    platform: Platform
    original_url: str
    resolved_url: str
    title: str
    author: Optional[str] = None
    author_avatar: Optional[str] = None
    caption: Optional[str] = None
    thumbnail_url: Optional[str] = None
    items: List[MediaItem] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    source_engine: str


class DownloadRequest(BaseModel):
    analysis_id: str = Field(..., min_length=1, max_length=128)
    item_indices: Optional[List[int]] = None
    format_id: Optional[str] = None
    audio_only: bool = False
    as_zip: bool = False


class DownloadJob(BaseModel):
    job_id: str
    status: JobStatus
    progress: float = 0.0
    speed: Optional[str] = None
    eta: Optional[str] = None
    filename: Optional[str] = None
    filesize_bytes: Optional[int] = None
    error: Optional[str] = None
    created_at: datetime


class HealthResponse(BaseModel):
    status: str
    ffmpeg: bool
    yt_dlp: bool
    gallery_dl: bool
    platforms: List[Platform]
