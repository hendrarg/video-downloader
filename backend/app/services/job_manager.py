import asyncio
import functools
import shutil
import time
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiofiles
import httpx

from app.config import get_settings
from app.models.schemas import (
    AnalyzeResponse,
    DownloadJob,
    DownloadRequest,
    JobStatus,
    MediaFormat,
    MediaItem,
    MediaType,
)
from app.services.extractors.base import ExtractionError, create_http_client, sanitize_filename
from app.services.extractors.ytdlp_helper import download_with_ytdlp


@dataclass
class CachedAnalysis:
    response: AnalyzeResponse
    stored_at: float


@dataclass
class JobRecord:
    job: DownloadJob
    file_path: Optional[Path] = None
    subscribers: List[asyncio.Queue] = field(default_factory=list)


def _format_speed(bps: Optional[float]) -> Optional[str]:
    if not bps or bps <= 0:
        return None
    if bps >= 1024 * 1024:
        return f"{bps / (1024 * 1024):.1f} MB/s"
    if bps >= 1024:
        return f"{bps / 1024:.0f} KB/s"
    return f"{bps:.0f} B/s"


def _format_eta(seconds: Optional[float]) -> Optional[str]:
    if seconds is None or seconds < 0:
        return None
    secs = int(seconds)
    mins, rem = divmod(secs, 60)
    if mins > 0:
        return f"{mins}m {rem:02d}s"
    return f"{rem}s"


class JobManager:
    def __init__(self) -> None:
        self._analyses: Dict[str, CachedAnalysis] = {}
        self._jobs: Dict[str, JobRecord] = {}
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._cleanup_task: Optional[asyncio.Task] = None

    def _get_semaphore(self) -> asyncio.Semaphore:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(get_settings().MAX_CONCURRENT_JOBS)
        return self._semaphore

    def store_analysis(self, response: AnalyzeResponse) -> None:
        self._analyses[response.analysis_id] = CachedAnalysis(
            response=response,
            stored_at=time.monotonic(),
        )

    def get_analysis(self, analysis_id: str) -> Optional[AnalyzeResponse]:
        cached = self._analyses.get(analysis_id)
        if not cached:
            return None
        ttl_sec = get_settings().ANALYSIS_TTL_MINUTES * 60
        if time.monotonic() - cached.stored_at > ttl_sec:
            self._analyses.pop(analysis_id, None)
            return None
        return cached.response

    def get_job(self, job_id: str) -> Optional[DownloadJob]:
        rec = self._jobs.get(job_id)
        return rec.job.model_copy() if rec else None

    def get_job_file(self, job_id: str) -> Optional[Path]:
        rec = self._jobs.get(job_id)
        if not rec or rec.job.status != JobStatus.COMPLETED or not rec.file_path:
            return None
        if not rec.file_path.exists():
            return None
        return rec.file_path

    def subscribe(self, job_id: str) -> Optional[asyncio.Queue]:
        rec = self._jobs.get(job_id)
        if not rec:
            return None
        q: asyncio.Queue = asyncio.Queue()
        q.put_nowait(rec.job.model_copy())
        rec.subscribers.append(q)
        return q

    def unsubscribe(self, job_id: str, q: asyncio.Queue) -> None:
        rec = self._jobs.get(job_id)
        if rec and q in rec.subscribers:
            rec.subscribers.remove(q)

    def _emit_job_update(self, job_id: str, **changes: Any) -> None:
        rec = self._jobs.get(job_id)
        if not rec:
            return
        for key, value in changes.items():
            setattr(rec.job, key, value)
        snapshot = rec.job.model_copy()
        for q in list(rec.subscribers):
            q.put_nowait(snapshot)

    def start_download_job(self, req: DownloadRequest) -> DownloadJob:
        analysis = self.get_analysis(req.analysis_id)
        if not analysis:
            raise KeyError("Analysis session expired or not found. Please analyze the URL again.")

        available = {item.index: item for item in analysis.items}
        if req.item_indices:
            selected_items = [available[idx] for idx in req.item_indices if idx in available]
        elif analysis.items:
            selected_items = [analysis.items[0]]
        else:
            selected_items = []

        if not selected_items:
            raise ValueError("No valid media items selected for download.")

        job_id = uuid.uuid4().hex[:12]
        job = DownloadJob(
            job_id=job_id,
            status=JobStatus.QUEUED,
            progress=0.0,
            created_at=datetime.now(timezone.utc),
        )
        self._jobs[job_id] = JobRecord(job=job)
        asyncio.create_task(self._execute_job(job_id, analysis, selected_items, req))
        return job.model_copy()

    async def _stream_url_to_file(
        self,
        url: str,
        dest: Path,
        job_id: str,
        base_progress: float = 0.0,
        span: float = 100.0,
    ) -> Path:
        async with create_http_client(timeout=60.0) as client:
            async with client.stream("GET", url) as resp:
                resp.raise_for_status()
                total = int(resp.headers.get("content-length") or 0)
                downloaded = 0
                started = time.monotonic()

                async with aiofiles.open(dest, "wb") as f:
                    async for chunk in resp.aiter_bytes(chunk_size=65536):
                        if not chunk:
                            continue
                        await f.write(chunk)
                        downloaded += len(chunk)
                        elapsed = max(time.monotonic() - started, 0.05)
                        bps = downloaded / elapsed
                        if total > 0:
                            pct = base_progress + (downloaded / total) * span
                            eta = (total - downloaded) / bps if bps > 0 else None
                        else:
                            pct = min(base_progress + span * 0.75, 95.0)
                            eta = None
                        self._emit_job_update(
                            job_id,
                            status=JobStatus.DOWNLOADING,
                            progress=round(min(pct, 99.0), 1),
                            speed=_format_speed(bps),
                            eta=_format_eta(eta),
                        )
        return dest

    @staticmethod
    def _find_format(item: MediaItem, format_id: Optional[str]) -> Optional[MediaFormat]:
        if not format_id:
            return item.formats[0] if item.formats else None
        for fmt in item.formats:
            if fmt.format_id == format_id:
                return fmt
        return item.formats[0] if item.formats else None

    async def _execute_job(
        self,
        job_id: str,
        analysis: AnalyzeResponse,
        items: List[MediaItem],
        req: DownloadRequest,
    ) -> None:
        download_dir = get_settings().resolved_download_dir()
        loop = asyncio.get_running_loop()
        safe_title = sanitize_filename(analysis.title, fallback=f"{analysis.platform.value}_{job_id}")

        try:
            async with self._get_semaphore():
                self._emit_job_update(job_id, status=JobStatus.DOWNLOADING, progress=1.0)

                if req.as_zip or len(items) > 1:
                    bundle_dir = download_dir / f"bundle_{job_id}"
                    bundle_dir.mkdir(parents=True, exist_ok=True)
                    saved_files: List[Path] = []
                    total_items = len(items)

                    for pos, item in enumerate(items):
                        base_pct = (pos / total_items) * 90.0
                        span = 90.0 / total_items
                        target_url = item.direct_url
                        ext = item.ext or ("jpg" if item.type == MediaType.PHOTO else "mp4")
                        item_name = f"{pos + 1:02d}_{sanitize_filename(item.title or f'item_{pos + 1}', max_len=40)}.{ext}"
                        item_path = bundle_dir / item_name

                        if target_url:
                            await self._stream_url_to_file(target_url, item_path, job_id, base_pct, span)
                            saved_files.append(item_path)
                        else:
                            stem = bundle_dir / f"{pos + 1:02d}_{sanitize_filename(item.title or 'media', max_len=40)}"
                            produced = await download_with_ytdlp(
                                analysis.resolved_url,
                                stem,
                                req.format_id,
                                req.audio_only,
                            )
                            saved_files.append(produced)

                    self._emit_job_update(job_id, status=JobStatus.PROCESSING, progress=94.0, speed=None, eta=None)
                    zip_filename = f"{safe_title}_{job_id[:6]}.zip"
                    zip_path = download_dir / zip_filename
                    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                        for fpath in saved_files:
                            zf.write(fpath, arcname=fpath.name)
                    shutil.rmtree(bundle_dir, ignore_errors=True)

                    final_path = zip_path
                else:
                    item = items[0]
                    chosen_fmt = self._find_format(item, req.format_id)
                    use_direct_url: Optional[str] = None
                    expected_ext = item.ext or "mp4"

                    if analysis.source_engine != "yt-dlp":
                        if req.audio_only and chosen_fmt and chosen_fmt.direct_url and chosen_fmt.ext == "mp3":
                            use_direct_url = chosen_fmt.direct_url
                            expected_ext = "mp3"
                        elif not req.audio_only:
                            if item.type == MediaType.PHOTO and item.direct_url:
                                use_direct_url = item.direct_url
                                expected_ext = item.ext or "jpg"
                            elif chosen_fmt and chosen_fmt.direct_url and not chosen_fmt.is_audio_only:
                                use_direct_url = chosen_fmt.direct_url
                                expected_ext = chosen_fmt.ext or "mp4"
                            elif item.type == MediaType.AUDIO and item.direct_url:
                                use_direct_url = item.direct_url
                                expected_ext = item.ext or "mp3"
                    elif not req.audio_only and item.type == MediaType.PHOTO and item.direct_url:
                        use_direct_url = item.direct_url
                        expected_ext = item.ext or "jpg"

                    if use_direct_url:
                        final_filename = f"{safe_title}_{job_id[:6]}.{expected_ext}"
                        final_path = download_dir / final_filename
                        await self._stream_url_to_file(use_direct_url, final_path, job_id)
                    else:
                        stem = download_dir / f"{safe_title}_{job_id[:6]}"

                        def _progress_hook(d: Dict[str, Any]) -> None:
                            status = d.get("status")
                            if status == "downloading":
                                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                                dl = d.get("downloaded_bytes") or 0
                                pct = (dl / total * 95.0) if total else 15.0
                                loop.call_soon_threadsafe(
                                    functools.partial(
                                        self._emit_job_update,
                                        job_id,
                                        status=JobStatus.DOWNLOADING,
                                        progress=round(min(pct, 95.0), 1),
                                        speed=_format_speed(d.get("speed")),
                                        eta=_format_eta(d.get("eta")),
                                    )
                                )
                            elif status == "finished":
                                loop.call_soon_threadsafe(
                                    functools.partial(
                                        self._emit_job_update,
                                        job_id,
                                        status=JobStatus.PROCESSING,
                                        progress=96.0,
                                        speed=None,
                                        eta=None,
                                    )
                                )

                        final_path = await download_with_ytdlp(
                            analysis.resolved_url,
                            stem,
                            req.format_id,
                            req.audio_only,
                            progress_cb=_progress_hook,
                        )

                rec = self._jobs.get(job_id)
                if rec:
                    rec.file_path = final_path
                size = final_path.stat().st_size if final_path.exists() else None
                self._emit_job_update(
                    job_id,
                    status=JobStatus.COMPLETED,
                    progress=100.0,
                    speed=None,
                    eta=None,
                    filename=final_path.name,
                    filesize_bytes=size,
                )
        except ExtractionError as exc:
            self._emit_job_update(job_id, status=JobStatus.FAILED, error=str(exc), speed=None, eta=None)
        except httpx.HTTPError as exc:
            self._emit_job_update(
                job_id, status=JobStatus.FAILED, error=f"Network error while downloading media: {exc}", speed=None, eta=None
            )
        except Exception as exc:
            self._emit_job_update(job_id, status=JobStatus.FAILED, error=f"Download failed: {exc}", speed=None, eta=None)

    def cleanup_expired(self) -> None:
        settings = get_settings()
        now_wall = time.time()
        max_age_sec = settings.MAX_FILE_AGE_MINUTES * 60
        download_dir = settings.resolved_download_dir()

        for entry in download_dir.iterdir():
            try:
                if now_wall - entry.stat().st_mtime > max_age_sec:
                    if entry.is_dir():
                        shutil.rmtree(entry, ignore_errors=True)
                    else:
                        entry.unlink(missing_ok=True)
            except OSError:
                pass

        now_mono = time.monotonic()
        ttl_sec = settings.ANALYSIS_TTL_MINUTES * 60
        expired_keys = [k for k, v in self._analyses.items() if now_mono - v.stored_at > ttl_sec]
        for k in expired_keys:
            self._analyses.pop(k, None)

    async def _cleanup_loop(self) -> None:
        while True:
            await asyncio.sleep(600)
            self.cleanup_expired()

    def start_background_tasks(self) -> None:
        if self._cleanup_task is None or self._cleanup_task.done():
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())

    async def stop_background_tasks(self) -> None:
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass


job_manager = JobManager()
