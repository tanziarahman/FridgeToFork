import pytest

from fridge_to_fork.config import ConfigurationError, load_settings


def clear_config_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("APP_ENV", "APP_PORT", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)


def test_missing_required_configuration_names_fields_without_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_config_env(monkeypatch)

    with pytest.raises(ConfigurationError) as exc_info:
        load_settings()

    message = str(exc_info.value)
    assert "APP_ENV" in message
    assert "DATABASE_URL" in message


def test_invalid_database_url_fails_without_leaking_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_config_env(monkeypatch)
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", "mysql://user:supersecret@db:3306/app")

    with pytest.raises(ConfigurationError) as exc_info:
        load_settings()

    message = str(exc_info.value)
    assert "DATABASE_URL" in message
    assert "supersecret" not in message


def test_test_environment_rejects_non_test_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_config_env(monkeypatch)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:secret@db:5432/fridge_to_fork")

    with pytest.raises(ConfigurationError) as exc_info:
        load_settings()

    message = str(exc_info.value)
    assert "test" in message.lower()
    assert "secret" not in message
