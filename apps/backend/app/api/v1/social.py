from fastapi import APIRouter, Response
from sqlalchemy import select

from app.db.models import Platform, SocialAccount
from app.deps import CurrentUser, DbSession
from app.pagination import Pagination, paginate
from app.schemas import AccountOut, ConnectOut, Page
from app.services import publishing

router = APIRouter(prefix="/social", tags=["social"])


@router.get("/accounts", response_model=Page[AccountOut])
def list_accounts(user: CurrentUser, db: DbSession, page: Pagination) -> Page[AccountOut]:
    rows, nxt = paginate(db, select(SocialAccount).where(SocialAccount.user_id == user.id), SocialAccount, page)
    return Page[AccountOut](items=[AccountOut.model_validate(r) for r in rows], next_cursor=nxt)


@router.post("/connect/{platform}", response_model=ConnectOut)
def connect(platform: Platform, user: CurrentUser, db: DbSession) -> ConnectOut:
    acc = publishing.connect_account(db, user, platform)
    return ConnectOut(account=AccountOut.model_validate(acc))


@router.delete("/accounts/{account_id}", status_code=204)
def disconnect(account_id: str, user: CurrentUser, db: DbSession) -> Response:
    publishing.disconnect_account(db, user, account_id)
    return Response(status_code=204)
