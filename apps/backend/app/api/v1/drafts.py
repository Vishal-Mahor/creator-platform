from fastapi import APIRouter
from sqlalchemy import select

from app.db.models import Draft
from app.deps import CurrentUser, DbSession
from app.errors import ValidationFailed
from app.pagination import Pagination, paginate
from app.schemas import ApproveIn, DraftOut, DraftPatch, Page, RejectIn
from app.services import media

router = APIRouter(prefix="/drafts", tags=["drafts"])


@router.get("", response_model=Page[DraftOut])
def list_drafts(user: CurrentUser, db: DbSession, page: Pagination) -> Page[DraftOut]:
    rows, nxt = paginate(db, select(Draft).where(Draft.user_id == user.id), Draft, page)
    return Page[DraftOut](items=[DraftOut.model_validate(r) for r in rows], next_cursor=nxt)


@router.get("/{draft_id}", response_model=DraftOut)
def get_draft(draft_id: str, user: CurrentUser, db: DbSession) -> object:
    return media.get_draft(db, user, draft_id)


@router.put("/{draft_id}", response_model=DraftOut)
def update(draft_id: str, body: DraftPatch, user: CurrentUser, db: DbSession) -> object:
    return media.update_draft(db, user, draft_id, body)


@router.post("/{draft_id}/approve", response_model=DraftOut)
def approve(draft_id: str, user: CurrentUser, db: DbSession, body: ApproveIn | None = None) -> object:
    if body is not None and not body.approved:
        raise ValidationFailed("Use the reject endpoint to reject a draft", code="use_reject")
    return media.approve_draft(db, user, draft_id)


@router.post("/{draft_id}/reject", response_model=DraftOut)
def reject(draft_id: str, body: RejectIn, user: CurrentUser, db: DbSession) -> object:
    return media.reject_draft(db, user, draft_id, body.reason)
