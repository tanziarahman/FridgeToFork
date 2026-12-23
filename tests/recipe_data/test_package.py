import importlib

import pytest


def test_recipe_data_package_imports_without_usda_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("FDC_API_KEY", raising=False)
    monkeypatch.delenv("USDA_API_KEY", raising=False)

    module = importlib.import_module("fridge_to_fork.recipe_data")

    assert module.__name__ == "fridge_to_fork.recipe_data"
