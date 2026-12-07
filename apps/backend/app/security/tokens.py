import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Any

import jwt

from app import clock
from app.config import get_settings
from app.errors import Unauthorized

ALGORITHM = "HS256"


def create_access_token(user_id: str, now: datetime | None = None) -> tuple[str, int]:
    s = get_settings()
    now = now or clock.utcnow()
    expires = now + timedelta(minutes=s.access_token_minutes)
    payload = {
        "sub": user_id,
        "typ": "access",
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, s.jwt_secret.get_secret_value(), algorithm=ALGORITHM), s.access_token_minutes * 60


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            options={"require": ["exp", "sub", "typ"]},
        )
    except jwt.PyJWTError as exc:
        raise Unauthorized("Invalid or expired session", code="invalid_token") from exc
    if payload.get("typ") != "access":
        raise Unauthorized("Invalid token type", code="invalid_token")
    return payload


def new_opaque_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    """Opaque tokens are stored only as a SHA-256 hash."""
    return hashlib.sha256(token.encode()).hexdigest()
