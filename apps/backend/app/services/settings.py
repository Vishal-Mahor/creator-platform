from typing import Any

from sqlalchemy.orm import Session

from app import clock
from app.config import get_settings
from app.db.models import AppSetting
from app.errors import ValidationFailed
from app.services.audit import audit

KEY = "settings"


def _defaults() -> dict[str, Any]:
    s = get_settings()
    providers = [
        {"id": "ollama", "name": "Ollama (local)", "enabled": True, "model": s.ollama_model, "local": True},
        {"id": "openai", "name": "OpenAI", "enabled": False, "model": "", "local": False},
        {"id": "anthropic", "name": "Anthropic", "enabled": False, "model": "", "local": False},
        {"id": "gemini", "name": "Gemini", "enabled": False, "model": "", "local": False},
    ]
    if s.app_env != "production":
        providers.insert(
            1, {"id": "fake", "name": "Offline demo (no AI)", "enabled": True, "model": "demo", "local": True}
        )
    return {
        "publishing_paused": s.publishing_paused_default,
        "cloud_ai_allowed": s.cloud_ai_allowed,
        "default_provider": s.ai_default_provider,
        "providers": providers,
        "daily_publish_cap": 2,
        "missed_policy": "publish_if_within_grace",
        "grace_window_minutes": 30,
    }


def get_app_settings(db: Session) -> dict[str, Any]:
    row = db.get(AppSetting, KEY)
    return {**_defaults(), **(row.value if row else {})}


def is_paused(db: Session) -> bool:
    return bool(get_app_settings(db)["publishing_paused"])


def update_app_settings(db: Session, patch: dict[str, Any], user_id: str) -> dict[str, Any]:
    current = get_app_settings(db)
    new = {**current, **patch}

    ids = {p["id"] for p in new["providers"]}
    if new["default_provider"] not in ids:
        raise ValidationFailed("Unknown default provider", code="unknown_provider")
    if not new["cloud_ai_allowed"]:
        # Privacy rule: cloud providers cannot stay enabled while cloud AI is off.
        for p in new["providers"]:
            if not p["local"]:
                p["enabled"] = False
    default = next(p for p in new["providers"] if p["id"] == new["default_provider"])
    if not default["enabled"]:
        raise ValidationFailed("The default provider must be enabled", code="provider_disabled")

    row = db.get(AppSetting, KEY)
    if row is None:
        db.add(AppSetting(key=KEY, value=new, updated_at=clock.utcnow()))
    else:
        row.value = new
        row.updated_at = clock.utcnow()
    if new["publishing_paused"] != current["publishing_paused"]:
        audit(db, "publishing.paused" if new["publishing_paused"] else "publishing.resumed", user_id=user_id)
    if new["cloud_ai_allowed"] != current["cloud_ai_allowed"]:
        audit(db, "ai.cloud_allowed_changed", user_id=user_id, allowed=new["cloud_ai_allowed"])
    db.commit()
    return new
