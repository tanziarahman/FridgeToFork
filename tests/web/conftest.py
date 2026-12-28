"""Fixtures for browser API and local frontend tests."""

from __future__ import annotations

from argparse import Namespace
from urllib.parse import quote, urlencode

import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import conninfo_to_dict

from fridge_to_fork.accounts import FakeIdentityProvider
from fridge_to_fork.config import Settings
from fridge_to_fork.ingredient_roles.classifier import FakeRoleClassifier
from fridge_to_fork.main import create_app
from fridge_to_fork.recipe_data.importer import stage_import
from fridge_to_fork.recipe_data.roles import (
    ClassificationRunRequest,
    run_role_classification,
)
from fridge_to_fork.recipe_data.snapshots.promotion import promote_snapshot

SNAPSHOT_VERSION = "snap-web"
TEST_PASSWORD = "secret-pass-1"


def seed_catalogue(bundle_builder, database_url: str) -> None:
    written = bundle_builder.write(
        snapshot_version=SNAPSHOT_VERSION,
        source_rows=bundle_builder.default_source_rows(),
        nutrition_rows=bundle_builder.default_nutrition_rows(),
        gram_rows=bundle_builder.default_gram_rows(),
    )
    staged = stage_import(database_url, written.request)
    assert staged.status.value == "validated"
    run_role_classification(
        database_url,
        ClassificationRunRequest(
            snapshot_version=SNAPSHOT_VERSION,
            classifier_version="cls-web-v1",
            report_root=written.request.report_root,
        ),
        FakeRoleClassifier(),
    )
    promote_snapshot(database_url, SNAPSHOT_VERSION, approved_by="owner@demo")


def register_and_verify(client: TestClient, email: str, password: str = TEST_PASSWORD) -> dict:
    registered = client.post(
        "/api/auth/register", json={"email": email, "password": password}
    )
    assert registered.status_code == 200, registered.text
    code = registered.json()["dev_otp"]
    verified = client.post(
        "/api/auth/verify", json={"email": email, "code": code}
    )
    assert verified.status_code == 200, verified.text
    return verified.json()["account"]


def _as_postgres_url(conninfo: str) -> str:
    if conninfo.startswith(("postgresql://", "postgres://")):
        return conninfo
    parts = conninfo_to_dict(conninfo)
    user = quote(str(parts.get("user", "")), safe="")
    password = quote(str(parts.get("password", "")), safe="")
    auth = f"{user}:{password}@" if password else (f"{user}@" if user else "")
    host = parts["host"]
    port = f":{parts['port']}" if parts.get("port") else ""
    dbname = parts["dbname"]
    extra = {
        key: value
        for key, value in parts.items()
        if key not in {"user", "password", "host", "port", "dbname"}
    }
    query = f"?{urlencode(extra, quote_via=quote)}" if extra else ""
    return f"postgresql://{auth}{host}{port}/{dbname}{query}"


@pytest.fixture
def web_env(isolated_database_url, bundle_builder):
    database_url = _as_postgres_url(isolated_database_url)
    seed_catalogue(bundle_builder, database_url)
    identity = FakeIdentityProvider()
    settings = Settings(
        APP_ENV="test",
        APP_PORT=8000,
        DATABASE_URL=database_url,
    )
    app = create_app(settings, identity_provider=identity)
    with TestClient(app) as client:
        yield Namespace(
            client=client,
            identity=identity,
            database_url=database_url,
            settings=settings,
            app=app,
        )


@pytest.fixture
def authed_client(web_env):
    register_and_verify(web_env.client, "chef@example.test")
    return web_env.client
