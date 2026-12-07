import secrets
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.config import get_settings
from app.db.base import new_id
from app.db.models import RefreshToken, User
from app.errors import Conflict, NotFound, Unauthorized
from app.security.passwords import hash_password, needs_rehash, verify_password
from app.security.ratelimit import LoginLimiter
from app.security.tokens import create_access_token, hash_token, new_opaque_token
from app.services.audit import audit

_limiter: LoginLimiter | None = None


def get_limiter() -> LoginLimiter:
    global _limiter
    if _limiter is None:
        s = get_settings()
        _limiter = LoginLimiter(s.login_max_failures, s.login_window_seconds)
    return _limiter


def reset_limiter() -> None:
    global _limiter
    _limiter = None


def normalize_email(email: str) -> str:
    return email.strip().lower()


def create_user(db: Session, email: str, password: str) -> User:
    user = User(email=normalize_email(email), password_hash=hash_password(password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict("A user with this email already exists", code="email_taken") from exc
    return user


def register_first_user(db: Session, email: str, password: str) -> User:
    """Bootstrap only: registration closes as soon as one user exists."""
    if db.scalar(select(User.id).limit(1)) is not None:
        raise NotFound("Not found")  # deliberately indistinguishable from a missing route
    user = create_user(db, email, password)
    audit(db, "user.registered", user_id=user.id, entity_type="user", entity_id=user.id)
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str, ip: str) -> User:
    email = normalize_email(email)
    keys = [f"ip:{ip}", f"email:{email}"]
    limiter = get_limiter()
    limiter.check(keys)
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(user.password_hash if user else None, password)
    if not ok or user is None or not user.is_active:
        limiter.failure(keys)
        audit(db, "auth.login_failed", user_id=user.id if user else None, ip=ip, email=email)
        db.commit()
        raise Unauthorized("Invalid email or password", code="invalid_credentials")
    limiter.success(keys)
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    audit(db, "auth.login", user_id=user.id, ip=ip)
    db.commit()
    return user


def _new_refresh(
    db: Session, user_id: str, family_id: str, user_agent: str | None, now: datetime
) -> tuple[RefreshToken, str]:
    raw = new_opaque_token()
    row = RefreshToken(
        user_id=user_id,
        token_hash=hash_token(raw),
        family_id=family_id,
        expires_at=now + timedelta(days=get_settings().refresh_token_days),
        user_agent=(user_agent or "")[:255] or None,
        created_at=now,
    )
    db.add(row)
    db.flush()
    return row, raw


def issue_session(db: Session, user: User, user_agent: str | None = None) -> tuple[str, str, int]:
    now = clock.utcnow()
    _, raw_refresh = _new_refresh(db, user.id, new_id(), user_agent, now)
    access, expires_in = create_access_token(user.id, now)
    db.commit()
    return access, raw_refresh, expires_in


def rotate_refresh(db: Session, raw_refresh: str | None, user_agent: str | None = None) -> tuple[User, str, str, int]:
    """Exchange a refresh token for a new pair. Reusing an old token revokes the whole family."""
    if not raw_refresh:
        raise Unauthorized("Not signed in", code="no_session")
    now = clock.utcnow()
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh)))
    if row is None:
        raise Unauthorized("Session expired", code="invalid_refresh")
    if row.revoked_at is not None:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        audit(db, "auth.refresh_reuse_detected", user_id=row.user_id, family_id=row.family_id)
        db.commit()
        raise Unauthorized("Session expired", code="token_reuse")
    if row.expires_at <= now:
        raise Unauthorized("Session expired", code="invalid_refresh")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise Unauthorized("Session expired", code="invalid_refresh")
    new_row, new_raw = _new_refresh(db, user.id, row.family_id, user_agent, now)
    row.revoked_at = now
    row.replaced_by = new_row.id
    access, expires_in = create_access_token(user.id, now)
    db.commit()
    return user, access, new_raw, expires_in


def revoke_session(db: Session, raw_refresh: str | None, user_id: str | None = None) -> None:
    if raw_refresh:
        row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh)))
        if row:
            db.execute(
                update(RefreshToken)
                .where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None))
                .values(revoked_at=clock.utcnow())
            )
            audit(db, "auth.logout", user_id=row.user_id)
    db.commit()


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)
