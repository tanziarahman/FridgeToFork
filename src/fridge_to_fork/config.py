from typing import Literal
from urllib.parse import urlparse

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigurationError(RuntimeError):
    """Raised when startup configuration is missing or invalid."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=None,
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["development", "test", "production"]
    app_port: int = Field(default=8000, ge=1, le=65535)
    database_url: str

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if (
            parsed.scheme not in {"postgresql", "postgres"}
            or not parsed.hostname
            or not parsed.path.strip("/")
        ):
            raise ValueError("must be a PostgreSQL URL with a host and database name")
        return value

    @model_validator(mode="after")
    def require_isolated_test_database(self) -> "Settings":
        if self.app_env == "test":
            database_name = urlparse(self.database_url).path.lstrip("/")
            if not database_name.endswith("_test"):
                raise ValueError(
                    "APP_ENV=test requires a test database name ending in _test"
                )
        return self


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        details = []
        for error in exc.errors():
            location = error.get("loc") or ("configuration",)
            field_name = ".".join(str(part) for part in location).upper()
            message = str(error["msg"]).removeprefix("Value error, ")
            details.append(f"{field_name}: {message}")
        raise ConfigurationError(
            "Invalid configuration: " + "; ".join(details)
        ) from None
