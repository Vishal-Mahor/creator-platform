from fastapi import APIRouter
from sqlalchemy import select

from app.db.models import BackgroundJob
from app.deps import CurrentUser, DbSession
from app.errors import NotFound
from app.jobs import service as jobs
from app.pagination import Pagination, paginate
from app.schemas import JobOut, Page

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _owned(job: BackgroundJob | None, user_id: str) -> BackgroundJob:
    # Single-user app: jobs carry their owner in the payload when they have one.
    if job is None or job.payload.get("user_id", user_id) != user_id:
        raise NotFound("Job not found")
    return job


@router.get("", response_model=Page[JobOut])
def list_jobs(user: CurrentUser, db: DbSession, page: Pagination) -> Page[JobOut]:
    rows, nxt = paginate(db, select(BackgroundJob), BackgroundJob, page)
    rows = [r for r in rows if r.payload.get("user_id", user.id) == user.id]
    return Page[JobOut](items=[JobOut.model_validate(r) for r in rows], next_cursor=nxt)


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: str, user: CurrentUser, db: DbSession) -> object:
    return _owned(db.get(BackgroundJob, job_id), user.id)


@router.post("/{job_id}/cancel", response_model=JobOut)
def cancel(job_id: str, user: CurrentUser, db: DbSession) -> object:
    _owned(db.get(BackgroundJob, job_id), user.id)
    return jobs.cancel(db, job_id)
