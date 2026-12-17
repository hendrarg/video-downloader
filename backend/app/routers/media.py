import asyncio
import json
import uuid
from typing import AsyncGenerator

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, Response, StreamingResponse

from app.models.schemas import AnalyzeRequest, AnalyzeResponse, DownloadJob, DownloadRequest, JobStatus
from app.services.detector import InvalidUrlError, is_allowed_image_proxy_url, validate_and_detect_platform
from app.services.extractors import ExtractionError, get_extractor
from app.services.extractors.base import create_http_client
from app.services.job_manager import job_manager

router = APIRouter(prefix="/api", tags=["media"])

MAX_PROXY_IMAGE_BYTES = 10 * 1024 * 1024


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_media(payload: AnalyzeRequest) -> AnalyzeResponse:
    try:
        platform = validate_and_detect_platform(payload.url)
    except InvalidUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    analysis_id = uuid.uuid4().hex[:14]
    extractor = get_extractor(platform)
    try:
        result = await extractor.analyze(payload.url.strip(), analysis_id)
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except InvalidUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    job_manager.store_analysis(result)
    return result


@router.post("/download", response_model=DownloadJob)
async def create_download(payload: DownloadRequest) -> DownloadJob:
    try:
        return job_manager.start_download_job(payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/jobs/{job_id}", response_model=DownloadJob)
async def get_job_status(job_id: str) -> DownloadJob:
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Download job not found.")
    return job


@router.get("/jobs/{job_id}/events")
async def stream_job_events(job_id: str) -> StreamingResponse:
    queue = job_manager.subscribe(job_id)
    if not queue:
        raise HTTPException(status_code=404, detail="Download job not found.")

    async def _event_generator() -> AsyncGenerator[str, None]:
        try:
            while True:
                try:
                    snapshot: DownloadJob = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(snapshot.model_dump(mode='json'))}\n\n"
                    if snapshot.status in {JobStatus.COMPLETED, JobStatus.FAILED}:
                        break
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            job_manager.unsubscribe(job_id, queue)

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/jobs/{job_id}/file")
async def download_job_file(job_id: str) -> FileResponse:
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Download job not found.")
    if job.status != JobStatus.COMPLETED:
        raise HTTPException(status_code=409, detail="Download is not completed yet.")
    file_path = job_manager.get_job_file(job_id)
    if not file_path:
        raise HTTPException(status_code=410, detail="Downloaded file has expired or was cleaned up.")

    return FileResponse(
        path=file_path,
        filename=job.filename or file_path.name,
        media_type="application/octet-stream",
    )


@router.get("/proxy-image")
async def proxy_image(url: str = Query(..., min_length=8, max_length=2048)) -> Response:
    if not is_allowed_image_proxy_url(url):
        raise HTTPException(status_code=400, detail="Image URL host is not allowed for proxying.")

    async with create_http_client(timeout=15.0) as client:
        try:
            resp = await client.get(url, headers={"Referer": ""})
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Failed to fetch thumbnail: {exc}") from exc

    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Upstream thumbnail returned HTTP {resp.status_code}.")

    content_type = resp.headers.get("content-type", "").split(";")[0].strip().lower()
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="Upstream resource is not an image.")
    if len(resp.content) > MAX_PROXY_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Thumbnail exceeds maximum allowed size.")

    return Response(
        content=resp.content,
        media_type=content_type,
        headers={"Cache-Control": "public, max-age=1800"},
    )
