from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import health, media
from app.services.job_manager import job_manager


@asynccontextmanager
async def lifespan(_: FastAPI):
    job_manager.start_background_tasks()
    try:
        yield
    finally:
        await job_manager.stop_background_tasks()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="KlipBox Media Downloader API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {
            "service": "KlipBox API",
            "health": "/api/health",
            "docs": "/docs",
        }

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon() -> Response:
        return Response(status_code=204)

    app.include_router(health.router)
    app.include_router(media.router)
    return app


app = create_app()
