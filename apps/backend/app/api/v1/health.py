import shutil
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Response
from sqlalchemy import text

from app.config import get_settings
from app.db.base import get_engine

router = APIRouter(prefix="/health", tags=["health"])
MIN_FREE_MB = 500


@router.get("/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready(response: Response) -> dict[str, Any]:
    s = get_settings()
    checks: dict[str, dict[str, Any]] = {}

    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        checks["database"] = {"ok": True}
    except Exception as exc:
        checks["database"] = {"ok": False, "error": type(exc).__name__}

    root = Path(s.storage_root)
    try:
        root.mkdir(parents=True, exist_ok=True)
        probe = root / ".write-test"
        probe.write_text("ok")
        probe.unlink()
        free_mb = shutil.disk_usage(root).free // (1024 * 1024)
        checks["storage"] = {"ok": free_mb >= MIN_FREE_MB, "free_mb": free_mb}
    except OSError as exc:
        checks["storage"] = {"ok": False, "error": type(exc).__name__}

    ok = all(c["ok"] for c in checks.values())

    # Informational only: a missing local model should not make the whole API unready.
    if s.ai_default_provider == "ollama":
        try:
            httpx.get(f"{s.ollama_base_url}/api/tags", timeout=1.0).raise_for_status()
            checks["ollama"] = {"ok": True}
        except httpx.HTTPError:
            checks["ollama"] = {"ok": False, "note": "not reachable; script generation will fail until it is"}

    response.status_code = 200 if ok else 503
    return {"status": "ok" if ok else "unavailable", "checks": checks}
