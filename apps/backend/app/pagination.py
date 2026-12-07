import base64
from datetime import datetime
from typing import Annotated, Any

from fastapi import Depends, Query
from sqlalchemy import Select, and_, or_
from sqlalchemy.orm import Session

from app.errors import ValidationFailed


class PageParams:
    def __init__(
        self, limit: Annotated[int, Query(ge=1, le=500)] = 200, cursor: Annotated[str | None, Query()] = None
    ) -> None:
        self.limit = limit
        self.cursor = cursor


Pagination = Annotated[PageParams, Depends()]


def _encode(ts: datetime, row_id: str) -> str:
    return base64.urlsafe_b64encode(f"{ts.isoformat()}|{row_id}".encode()).decode()


def _decode(cursor: str) -> tuple[datetime, str]:
    try:
        ts, _, row_id = base64.urlsafe_b64decode(cursor.encode()).decode().partition("|")
        return datetime.fromisoformat(ts), row_id
    except ValueError as exc:
        raise ValidationFailed("Invalid cursor", code="bad_cursor") from exc


def paginate(db: Session, stmt: Select[Any], model: Any, page: PageParams) -> tuple[list[Any], str | None]:
    """Keyset pagination, newest first. Returns (rows, next_cursor)."""
    if page.cursor:
        ts, row_id = _decode(page.cursor)
        stmt = stmt.where(or_(model.created_at < ts, and_(model.created_at == ts, model.id < row_id)))
    rows = list(db.scalars(stmt.order_by(model.created_at.desc(), model.id.desc()).limit(page.limit + 1)).unique())
    next_cursor = None
    if len(rows) > page.limit:
        rows = rows[: page.limit]
        next_cursor = _encode(rows[-1].created_at, rows[-1].id)
    return rows, next_cursor
