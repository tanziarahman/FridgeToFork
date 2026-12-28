from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import Settings, load_settings
from .db import check_database
from .demo_seed import SeedCoordinator
from .web.container import build_services
from .web.routes_auth import router as auth_router
from .web.routes_conversations import meta_router
from .web.routes_conversations import router as conversations_router

_STATIC_DIR = Path(__file__).resolve().parent / "web" / "static"


def create_app(
    settings: Settings | None = None,
    *,
    identity_provider: object | None = None,
    seed_coordinator: SeedCoordinator | None = None,
) -> FastAPI:
    app_settings = settings if settings is not None else load_settings()
    services = build_services(
        app_settings,
        identity_provider=identity_provider,
        seed_coordinator=seed_coordinator,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if app_settings.app_env == "development":
            services.seed.start()
        yield

    app = FastAPI(title="FridgeToFork", lifespan=lifespan)
    app.state.settings = app_settings
    app.state.services = services

    @app.get("/health/live")
    def liveness() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    def readiness() -> JSONResponse:
        try:
            check_database(app_settings)
        except psycopg.Error:
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        return JSONResponse(content={"status": "ok"})

    app.include_router(auth_router)
    app.include_router(conversations_router)
    app.include_router(meta_router)

    if _STATIC_DIR.is_dir():
        app.mount(
            "/static",
            StaticFiles(directory=str(_STATIC_DIR)),
            name="static",
        )

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(_STATIC_DIR / "index.html")

    return app


app = create_app()
