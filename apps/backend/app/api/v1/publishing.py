from fastapi import APIRouter, status
from sqlalchemy import select

from app.db.models import PublishingJob
from app.deps import CurrentUser, DbSession
from app.errors import NotFound
from app.pagination import Pagination, paginate
from app.schemas import Page, PublishingJobOut, PublishNowIn
from app.services import publishing

router = APIRouter(prefix="/publishing", tags=["publishing"])


@router.get("/history", response_model=Page[PublishingJobOut])
def history(user: CurrentUser, db: DbSession, page: Pagination) -> Page[PublishingJobOut]:
    rows, nxt = paginate(db, select(PublishingJob).where(PublishingJob.user_id == user.id), PublishingJob, page)
    return Page[PublishingJobOut](items=[PublishingJobOut.model_validate(r) for r in rows], next_cursor=nxt)


@router.post("/publish-now", response_model=PublishingJobOut, status_code=status.HTTP_202_ACCEPTED)
def publish_now(body: PublishNowIn, user: CurrentUser, db: DbSession) -> object:
    return publishing.publish_now(db, user, body)


@router.get("/{job_id}", response_model=PublishingJobOut)
def get_job(job_id: str, user: CurrentUser, db: DbSession) -> object:
    job = db.scalar(select(PublishingJob).where(PublishingJob.id == job_id, PublishingJob.user_id == user.id))
    if job is None:
        raise NotFound("Publishing job not found")
    return job


@router.post("/{job_id}/retry", response_model=PublishingJobOut, status_code=status.HTTP_202_ACCEPTED)
def retry(job_id: str, user: CurrentUser, db: DbSession) -> object:
    return publishing.retry_publishing(db, user, job_id)
