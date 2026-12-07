from typing import Any

from sqlalchemy.orm import Session

from app import clock
from app.db.models import AuditLog


def audit(
    db: Session,
    action: str,
    *,
    user_id: str | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    ip: str | None = None,
    **details: Any,
) -> None:
    """Add an audit row to the current transaction (caller commits)."""
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            ip=ip,
            details=details,
            created_at=clock.utcnow(),
        )
    )
