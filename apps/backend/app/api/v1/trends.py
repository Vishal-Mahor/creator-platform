from fastapi import APIRouter, status
from sqlalchemy import select

from app.db.models import TrendIdea
from app.deps import CurrentUser, DbSession
from app.pagination import Pagination, paginate
from app.schemas import DiscoverIn, IdeaOut, IdeaStatusIn, JobAccepted, Page
from app.services import content

router = APIRouter(prefix="/trends", tags=["trends"])


@router.get("", response_model=Page[IdeaOut])
def list_ideas(user: CurrentUser, db: DbSession, page: Pagination) -> Page[IdeaOut]:
    rows, nxt = paginate(db, select(TrendIdea).where(TrendIdea.user_id == user.id), TrendIdea, page)
    return Page[IdeaOut](items=[IdeaOut.model_validate(r) for r in rows], next_cursor=nxt)


@router.post("/discover", response_model=JobAccepted, status_code=status.HTTP_202_ACCEPTED)
def discover(body: DiscoverIn, user: CurrentUser, db: DbSession) -> JobAccepted:
    job_id = content.start_discovery(db, user, body)
    return JobAccepted(job_id=job_id, status="queued", status_url=f"/api/v1/jobs/{job_id}")


@router.get("/{idea_id}", response_model=IdeaOut)
def get_idea(idea_id: str, user: CurrentUser, db: DbSession) -> object:
    return content.get_idea(db, user, idea_id)


@router.put("/{idea_id}", response_model=IdeaOut)
def set_status(idea_id: str, body: IdeaStatusIn, user: CurrentUser, db: DbSession) -> object:
    return content.set_idea_status(db, user, idea_id, body.status)
