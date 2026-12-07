from fastapi import APIRouter, Response
from sqlalchemy import select

from app.db.models import Schedule
from app.deps import CurrentUser, DbSession
from app.pagination import Pagination, paginate
from app.schemas import Page, ScheduleIn, ScheduleOut
from app.services import publishing

router = APIRouter(prefix="/schedules", tags=["schedules"])


@router.get("", response_model=Page[ScheduleOut])
def list_schedules(user: CurrentUser, db: DbSession, page: Pagination) -> Page[ScheduleOut]:
    rows, nxt = paginate(db, select(Schedule).where(Schedule.user_id == user.id), Schedule, page)
    return Page[ScheduleOut](items=[ScheduleOut.model_validate(r) for r in rows], next_cursor=nxt)


@router.post("", response_model=ScheduleOut, status_code=201)
def create(body: ScheduleIn, user: CurrentUser, db: DbSession) -> object:
    return publishing.create_schedule(db, user, body)


@router.delete("/{schedule_id}", status_code=204)
def cancel(schedule_id: str, user: CurrentUser, db: DbSession) -> Response:
    publishing.cancel_schedule(db, user, schedule_id)
    return Response(status_code=204)
