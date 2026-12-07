"""Chooses the AI provider. Cloud providers are never used unless explicitly allowed in settings."""

from collections.abc import Callable
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.ai.fake import FakeProvider
from app.ai.ollama import OllamaProvider
from app.ai.provider import AIProvider
from app.config import get_settings
from app.errors import Forbidden, NotImplementedYet, ValidationFailed
from app.services.settings import get_app_settings

# Tests replace this to point Ollama at a fake HTTP transport.
OLLAMA_TRANSPORT: httpx.BaseTransport | None = None


def _ollama(cfg: dict[str, Any]) -> AIProvider:
    s = get_settings()
    return OllamaProvider(
        s.ollama_base_url,
        cfg.get("model") or s.ollama_model,
        num_ctx=s.ollama_num_ctx,
        timeout=s.ollama_timeout_seconds,
        transport=OLLAMA_TRANSPORT,
    )


def _fake(_cfg: dict[str, Any]) -> AIProvider:
    return FakeProvider()


FACTORIES: dict[str, Callable[[dict[str, Any]], AIProvider]] = {"ollama": _ollama, "fake": _fake}


def get_provider(db: Session, provider_id: str | None = None) -> AIProvider:
    cfg_all = get_app_settings(db)
    pid = provider_id or cfg_all["default_provider"]
    cfg = next((p for p in cfg_all["providers"] if p["id"] == pid), None)
    if cfg is None:
        raise ValidationFailed(f"Unknown AI provider: {pid}", code="unknown_provider")
    if not cfg["enabled"]:
        raise ValidationFailed(f"AI provider '{cfg['name']}' is disabled in Settings", code="provider_disabled")
    if not cfg["local"] and not cfg_all["cloud_ai_allowed"]:
        raise Forbidden(
            "Cloud AI is turned off. Turn it on in Settings to use this provider.", code="cloud_ai_disabled"
        )
    factory = FACTORIES.get(pid)
    if factory is None:
        raise NotImplementedYet(f"The {cfg['name']} adapter is not built yet", code="provider_not_implemented")
    return factory(cfg)
