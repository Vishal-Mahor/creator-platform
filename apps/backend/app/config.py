from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_SECRET = "dev-only-change-me-dev-only-change-me"  # noqa: S105 - development default, rejected in production


class Settings(BaseSettings):
    """Application settings, loaded from environment variables (and .env in development)."""

    model_config = SettingsConfigDict(env_file=(".env", "../../.env"), extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"

    # Local libSQL/SQLite file by default. For Turso Cloud use:
    #   sqlite+libsql://<db-name>-<org>.turso.io?secure=true&authToken=<token>
    database_url: str = "sqlite+libsql:///./data/creator.db"
    storage_root: str = "./storage"

    # AI
    ai_default_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3.5:27b"
    ollama_num_ctx: int = 8192
    ollama_timeout_seconds: float = 300.0
    cloud_ai_allowed: bool = False

    # Security
    jwt_secret: SecretStr = SecretStr(_DEV_JWT_SECRET)
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    token_encryption_keys: SecretStr = SecretStr("")  # "key_id:base64key[,key_id2:base64key2]"
    cookie_secure: bool = False
    allowed_origins: str = "http://localhost:3000"
    login_max_failures: int = 5
    login_window_seconds: int = 900

    # Behaviour
    publishing_paused_default: bool = True
    job_lease_seconds: int = 60
    job_poll_seconds: float = 1.0
    scheduler_interval_seconds: float = 30.0
    renderer: Literal["placeholder"] = "placeholder"
    placeholder_render_seconds: float = 4.0
    publisher: Literal["dryrun"] = "dryrun"
    demo_accounts: bool = False  # allow creating fake social accounts so the UI can be tried
    discovery_keywords: str = (
        "python,rust,go,java,typescript,javascript,kubernetes,docker,postgres,sqlite,redis,"
        "api,database,cache,security,llm,ai,machine learning,compiler,linux,git,devops,cloud"
    )

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def keywords(self) -> list[str]:
        return [k.strip().lower() for k in self.discovery_keywords.split(",") if k.strip()]

    @model_validator(mode="after")
    def _production_requires_real_secrets(self) -> "Settings":
        if self.app_env == "production":
            secret = self.jwt_secret.get_secret_value()
            if secret == _DEV_JWT_SECRET or len(secret) < 32:
                raise ValueError("JWT_SECRET must be set to a random value of 32+ characters")
            if not self.token_encryption_keys.get_secret_value():
                raise ValueError("TOKEN_ENCRYPTION_KEYS must be set in production")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
