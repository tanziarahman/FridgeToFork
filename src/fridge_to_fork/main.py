import psycopg
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from .config import Settings, load_settings
from .db import check_database


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings if settings is not None else load_settings()
    app = FastAPI(title="FridgeToFork")
    app.state.settings = app_settings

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

    return app


app = create_app()
