from fastapi.testclient import TestClient

from fridge_to_fork.config import Settings, load_settings
from fridge_to_fork.main import create_app


def test_readiness_is_unavailable_when_database_is_unreachable() -> None:
    settings = Settings(
        APP_ENV="test",
        APP_PORT=8000,
        DATABASE_URL="postgresql://user:secret@127.0.0.1:1/fridge_to_fork_test",
    )
    client = TestClient(create_app(settings))

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_liveness_and_readiness_succeed_with_healthy_database() -> None:
    client = TestClient(create_app(load_settings()))

    assert client.get("/health/live").json() == {"status": "ok"}

    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
