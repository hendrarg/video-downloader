from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    DOWNLOAD_DIR: Path = Path("downloads")
    MAX_FILE_AGE_MINUTES: int = 30
    ANALYSIS_TTL_MINUTES: int = 30
    MAX_CONCURRENT_JOBS: int = 4
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,https://video-downloaders-rho.vercel.app"
    REQUEST_TIMEOUT_SECONDS: float = 25.0

    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    def resolved_download_dir(self) -> Path:
        base = Path(__file__).resolve().parent.parent
        path = self.DOWNLOAD_DIR if self.DOWNLOAD_DIR.is_absolute() else (base / self.DOWNLOAD_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
