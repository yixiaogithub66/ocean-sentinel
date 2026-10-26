from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")
    database_url: str = "postgresql+psycopg://ocean_app@127.0.0.1:55432/ocean_sentinel"
    sql_readonly_database_url: str = "postgresql+psycopg://ocean_reader@127.0.0.1:55432/ocean_sentinel"
    secret_key: str = Field(min_length=32)
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    sql_max_rows: int = Field(default=500, ge=1, le=5000)
    sql_timeout_ms: int = Field(default=5000, ge=100, le=30000)
    cors_origins: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173"]
    access_token_minutes: int = Field(default=480, ge=5, le=1440)
    bootstrap_admin_password: str = ""
    app_version: str = "1.0.0"

    @field_validator("database_url", "sql_readonly_database_url")
    @classmethod
    def postgres_only(cls, value: str) -> str:
        if not value.startswith("postgresql+psycopg://"):
            raise ValueError("PostgreSQL psycopg DSN is required; no SQLite fallback")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
