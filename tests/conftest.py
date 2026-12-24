from __future__ import annotations

import importlib.util
import os
import sys
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

_RECIPE_CONFTEST_PATH = Path(__file__).resolve().parent / "recipe_data" / "conftest.py"
_SPEC = importlib.util.spec_from_file_location("_ftf_recipe_data_conftest", _RECIPE_CONFTEST_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_RECIPE_CONFTEST = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _RECIPE_CONFTEST
_SPEC.loader.exec_module(_RECIPE_CONFTEST)
BundleBuilder = _RECIPE_CONFTEST.BundleBuilder


@pytest.fixture
def isolated_database_url():
    base_url = os.environ["DATABASE_URL"]
    schema = f"ftf_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(base_url, autocommit=True) as admin:
        admin.execute(f'CREATE SCHEMA "{schema}"')
    try:
        yield make_conninfo(base_url, options=f"-c search_path={schema}")
    finally:
        with psycopg.connect(base_url, autocommit=True) as admin:
            admin.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


@pytest.fixture
def bundle_builder(tmp_path: Path):
    return BundleBuilder(tmp_path)
