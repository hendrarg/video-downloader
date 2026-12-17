import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import AnalyzeResponse, MediaItem, MediaType, Platform
from app.services.job_manager import job_manager


def test_health_endpoint() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["yt_dlp"] is True
    assert data["platforms"] == ["tiktok", "youtube", "facebook", "x", "instagram"]


def test_analyze_rejects_invalid_and_telegram_urls() -> None:
    with TestClient(app) as client:
        resp = client.post("/api/analyze", json={"url": "https://t.me/somechannel/10"})
    assert resp.status_code == 400
    assert "Unsupported platform" in resp.json()["detail"]


def test_proxy_image_blocks_ssrf() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/proxy-image", params={"url": "http://127.0.0.1:8000/secret.png"})
    assert resp.status_code == 400


def test_download_zip_flow(tmp_path: Path) -> None:
    sample = AnalyzeResponse(
        analysis_id="test_analysis_zip",
        platform=Platform.X,
        original_url="https://x.com/demo/status/1",
        resolved_url="https://x.com/demo/status/1",
        title="Sample Album",
        items=[
            MediaItem(
                index=0,
                type=MediaType.PHOTO,
                title="Photo 1",
                direct_url="https://pbs.twimg.com/media/1.jpg",
                ext="jpg",
            ),
            MediaItem(
                index=1,
                type=MediaType.PHOTO,
                title="Photo 2",
                direct_url="https://pbs.twimg.com/media/2.jpg",
                ext="jpg",
            ),
        ],
        source_engine="fxtwitter",
    )

    async def fake_stream(url: str, dest: Path, job_id: str, base_progress: float = 0.0, span: float = 100.0) -> Path:
        dest.write_bytes(b"fake-jpeg-bytes")
        return dest

    with TestClient(app) as client:
        with patch("app.services.job_manager.get_settings") as mock_settings:
            settings_obj = mock_settings.return_value
            settings_obj.MAX_CONCURRENT_JOBS = 2
            settings_obj.ANALYSIS_TTL_MINUTES = 30
            settings_obj.MAX_FILE_AGE_MINUTES = 30
            settings_obj.resolved_download_dir.return_value = tmp_path

            job_manager.store_analysis(sample)
            with patch.object(job_manager, "_stream_url_to_file", new=AsyncMock(side_effect=fake_stream)):
                dl_resp = client.post(
                    "/api/download",
                    json={"analysis_id": "test_analysis_zip", "item_indices": [0, 1], "as_zip": True},
                )
                assert dl_resp.status_code == 200
                job_id = dl_resp.json()["job_id"]

                # Wait briefly for the background task to complete inside the event loop.
                status_data = None
                for _ in range(25):
                    st = client.get(f"/api/jobs/{job_id}")
                    assert st.status_code == 200
                    status_data = st.json()
                    if status_data["status"] == "completed":
                        break
                    import time

                    time.sleep(0.05)

                assert status_data is not None
                assert status_data["status"] == "completed"
                assert status_data["filename"].endswith(".zip")

                file_resp = client.get(f"/api/jobs/{job_id}/file")
                assert file_resp.status_code == 200
                zip_out = tmp_path / "downloaded.zip"
                zip_out.write_bytes(file_resp.content)
                with zipfile.ZipFile(zip_out, "r") as zf:
                    assert len(zf.namelist()) == 2
