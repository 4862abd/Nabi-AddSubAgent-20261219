from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class _EnvironmentSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="NABI_",
        extra="ignore",
        hide_input_in_errors=True,
    )


class Settings(_EnvironmentSettings):
    """Only app settings are validated during web server startup."""

    app_name: str = "Nabi API"
    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ]
    )
    reports_dir: Path = PROJECT_ROOT / "data" / "reports"
    logs_dir: Path = PROJECT_ROOT / "data" / "logs"

    # Backend-only registration. No API call is made during settings loading.
    openai_api_key: SecretStr | None = Field(
        default=None,
        validation_alias="OPENAI_API_KEY",
        exclude=True,
        repr=False,
    )
    openai_model: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPEN_CHAT_MODEL", "OPENAI_MODEL"),
    )
    openai_embedding_mode: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPENAI_EMBEDDING_MODE", "OPENAI_EMBEDDING_MODEL"),
    )

    @field_validator("openai_api_key", mode="before")
    @classmethod
    def normalize_optional_key(cls, value: str | SecretStr | None) -> str | SecretStr | None:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class PostgreSQLSettings(_EnvironmentSettings):
    """Validate DB options on explicit DB use, independently of app startup."""

    postgres_host: str | None = Field(default=None, validation_alias="PGHOST")
    postgres_port: int = Field(default=5432, ge=1, le=65535, validation_alias="PGPORT")
    postgres_database: str | None = Field(default=None, validation_alias="PGDATABASE")
    postgres_user: str | None = Field(default=None, validation_alias="PGUSER")
    postgres_password: SecretStr | None = Field(
        default=None,
        validation_alias="PGPASSWORD",
        exclude=True,
        repr=False,
    )
    postgres_sslmode: Literal[
        "disable", "allow", "prefer", "require", "verify-ca", "verify-full"
    ] | None = Field(default=None, validation_alias="PGSSLMODE")
    postgres_sslrootcert: str | None = Field(
        default=None,
        validation_alias="PGSSLROOTCERT",
    )
    postgres_connect_timeout: int = Field(
        default=60, ge=1, validation_alias="PGCONNECT_TIMEOUT"
    )

    @field_validator(
        "postgres_host", "postgres_database", "postgres_user",
        "postgres_sslrootcert", mode="before"
    )
    @classmethod
    def normalize_optional_postgres_setting(cls, value: str | None) -> str | None:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("postgres_sslmode", mode="before")
    @classmethod
    def normalize_sslmode(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.strip().lower() or None
        return value

    @field_validator("postgres_password", mode="before")
    @classmethod
    def normalize_optional_postgres_password(
        cls, value: str | SecretStr | None
    ) -> str | SecretStr | None:
        # Do not strip passwords: spaces may be part of an existing password.
        if value == "":
            return None
        return value


class RagSettings(_EnvironmentSettings):
    """Read the chunk limit for each PDF upload, independently of app startup."""

    chunk_size: int = Field(default=120, ge=1, validation_alias="RAG_CHUNK_SIZE")


class ChromaStoreSettings(_EnvironmentSettings):
    """Chroma path errors must not prevent the web server from starting."""

    chroma_dir: Path = Field(
        default=PROJECT_ROOT / "data" / "chroma",
        validation_alias=AliasChoices("CHROMA_DB_PATH", "NABI_CHROMA_DIR"),
    )

    @field_validator("chroma_dir", mode="before")
    @classmethod
    def resolve_chroma_dir(cls, value: str | Path) -> Path:
        if isinstance(value, str) and not value.strip():
            raise ValueError("CHROMA_DB_PATH must not be empty")
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path.resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_postgres_settings() -> PostgreSQLSettings:
    return PostgreSQLSettings()


@lru_cache
def get_chroma_settings() -> ChromaStoreSettings:
    return ChromaStoreSettings()
