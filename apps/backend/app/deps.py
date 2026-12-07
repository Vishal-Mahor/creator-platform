import secrets
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.base import get_db
from app.db.models import User
from app.errors import Forbidden, Unauthorized
from app.security.tokens import decode_access_token

ACCESS_COOKIE = "cp_access"
REFRESH_COOKIE = "cp_refresh"
SESSION_COOKIE = "cp_session"  # readable flag so the Next.js route guard can redirect to /login
CSRF_COOKIE = "cp_csrf"
CSRF_HEADER = "x-csrf-token"
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}

DbSession = Annotated[Session, Depends(get_db)]


def check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in get_settings().origins:
        raise Forbidden("Origin not allowed", code="bad_origin")


def check_csrf(request: Request) -> None:
    """Double-submit token plus Origin check. Applies to cookie-authenticated unsafe requests."""
    if request.method not in UNSAFE:
        return
    check_origin(request)
    cookie = request.cookies.get(CSRF_COOKIE, "")
    header = request.headers.get(CSRF_HEADER, "")
    if not cookie or not header or not secrets.compare_digest(cookie, header):
        raise Forbidden("Missing or invalid CSRF token", code="csrf_failed")


def get_current_user(request: Request, db: DbSession) -> User:
    bearer = request.headers.get("authorization", "")
    if bearer.lower().startswith("bearer "):
        token = bearer[7:].strip()  # API clients and tests; no cookies, so no CSRF risk
    else:
        token = request.cookies.get(ACCESS_COOKIE, "")
        if token:
            check_csrf(request)
    if not token:
        raise Unauthorized("Not signed in", code="not_authenticated")
    payload = decode_access_token(token)
    user = db.get(User, payload["sub"])
    if user is None or not user.is_active:
        raise Unauthorized("Not signed in", code="not_authenticated")
    request.state.user_id = user.id
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
