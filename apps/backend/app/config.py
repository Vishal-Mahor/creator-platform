from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment variables (and .env in development)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://creator:creator@localhost:5432/creator_db"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3.5:27b"
    ai_default_provider: str = "ollama"
    cloud_ai_allowed: bool = False

    storage_root: str = "./storage"

    jwt_secret: SecretStr = Field(default=SecretStr("dev-only-change-me"))
    token_encryption_keys: SecretStr = SecretStr("")
    cookie_secure: bool = False
    publishing_paused_default: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
