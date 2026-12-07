"""Database-backed job queue for SQLite/libSQL.

Claiming is a single atomic `UPDATE ... RETURNING`, so two workers can never take the same job.
A claimed job has a lease; workers extend it with heartbeats. If a worker dies, `reap` hands the
job on. Every state change checks `locked_by`, so a stalled worker cannot overwrite the result
of the worker that replaced it (fencing).
"""

import random
from datetime import datetime, timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.db.models import BackgroundJob, JobRun, JobStatus
from app.jobs.errors import LeaseLost


def _rowcount(result: Any) -> int:
    return int(cast(CursorResult[Any], result).rowcount)


ACTIVE = (JobStatus.pending, JobStatus.running, JobStatus.retrying)
CLAIMABLE = (JobStatus.pending, JobStatus.retrying)


def enqueue(
    db: Session,
    job_type: str,
    payload: dict[str, Any] | None = None,
    *,
    run_after: datetime | None = None,
    priority: int = 0,
    dedupe_key: str | None = None,
    max_attempts: int = 5,
    workflow_id: str | None = None,
    parent_job_id: str | None = None,
    correlation_id: str | None = None,
    commit: bool = True,
) -> BackgroundJob:
    """Add a job. With a dedupe_key, an identical job that is still active is returned instead."""
    now = clock.utcnow()

    def existing() -> BackgroundJob | None:
        if not dedupe_key:
            return None
        return db.scalar(
            select(BackgroundJob).where(BackgroundJob.dedupe_key == dedupe_key, BackgroundJob.status.in_(ACTIVE))
        )

    if (found := existing()) is not None:
        return found
    job = BackgroundJob(
        job_type=job_type,
        payload=payload or {},
        status=JobStatus.pending,
        priority=priority,
        run_after=run_after or now,
        max_attempts=max_attempts,
        dedupe_key=dedupe_key,
        workflow_id=workflow_id,
        parent_job_id=parent_job_id,
        correlation_id=correlation_id,
        created_at=now,
        updated_at=now,
    )
    db.add(job)
    try:
        if commit:
            db.commit()
        else:
            db.flush()
    except IntegrityError:
        db.rollback()
        found = existing()
        if found is None:
            raise
        return found
    return job


def claim(
    db: Session,
    worker_id: str,
    job_types: list[str],
    lease_seconds: int,
    *,
    limits: dict[str, int] | None = None,
    now: datetime | None = None,
) -> BackgroundJob | None:
    now = now or clock.utcnow()
    skip_types: list[str] = []
    if limits:
        running = dict(
            db.execute(
                select(BackgroundJob.job_type, func.count())
                .where(BackgroundJob.status == JobStatus.running)
                .group_by(BackgroundJob.job_type)
            ).all()
        )
        skip_types = [t for t, cap in limits.items() if running.get(t, 0) >= cap]
    candidate = (
        select(BackgroundJob.id)
        .where(
            BackgroundJob.status.in_(CLAIMABLE),
            BackgroundJob.run_after <= now,
            BackgroundJob.job_type.in_(job_types),
            BackgroundJob.job_type.not_in(skip_types),
        )
        .order_by(BackgroundJob.priority.desc(), BackgroundJob.run_after, BackgroundJob.created_at)
        .limit(1)
        .scalar_subquery()
    )
    rows = db.execute(
        update(BackgroundJob)
        .where(BackgroundJob.id == candidate, BackgroundJob.status.in_(CLAIMABLE))
        .values(
            status=JobStatus.running,
            locked_by=worker_id,
            locked_at=now,
            heartbeat_at=now,
            lease_expires_at=now + timedelta(seconds=lease_seconds),
            attempts=BackgroundJob.attempts + 1,
            updated_at=now,
        )
        .returning(BackgroundJob.id)
    ).all()
    # Commit the claim on its own. With the libSQL driver, running more statements after an
    # UPDATE ... RETURNING in the same transaction keeps the write lock held and stalls other workers.
    db.commit()
    if not rows:
        return None
    job = db.get(BackgroundJob, rows[0][0], populate_existing=True)
    assert job is not None
    db.add(JobRun(job_id=job.id, attempt=job.attempts, worker_id=worker_id, started_at=now))
    db.commit()
    return job


def _owned(job_id: str, worker_id: str) -> tuple[Any, ...]:
    return (BackgroundJob.id == job_id, BackgroundJob.locked_by == worker_id, BackgroundJob.status == JobStatus.running)


def _close_run(db: Session, job_id: str, attempt: int, outcome: str, error: str | None, now: datetime) -> None:
    db.execute(
        update(JobRun)
        .where(JobRun.job_id == job_id, JobRun.attempt == attempt)
        .values(finished_at=now, outcome=outcome, error=error)
    )


def heartbeat(db: Session, job_id: str, worker_id: str, lease_seconds: int, now: datetime | None = None) -> bool:
    now = now or clock.utcnow()
    res = db.execute(
        update(BackgroundJob)
        .where(*_owned(job_id, worker_id))
        .values(heartbeat_at=now, lease_expires_at=now + timedelta(seconds=lease_seconds))
    )
    db.commit()
    return _rowcount(res) > 0


def complete(
    db: Session, job_id: str, worker_id: str, result: dict[str, Any] | None = None, now: datetime | None = None
) -> None:
    now = now or clock.utcnow()
    job = db.get(BackgroundJob, job_id, populate_existing=True)
    res = db.execute(
        update(BackgroundJob)
        .where(*_owned(job_id, worker_id))
        .values(status=JobStatus.succeeded, result=result, finished_at=now, lease_expires_at=None, updated_at=now)
    )
    if _rowcount(res) == 0 or job is None:
        db.rollback()
        raise LeaseLost(job_id)
    _close_run(db, job_id, job.attempts, "succeeded", None, now)
    db.commit()


def backoff_seconds(attempt: int) -> float:
    base = min(3600.0, 5.0 * (2 ** max(0, attempt - 1)))
    return float(base * random.uniform(0.5, 1.5))  # noqa: S311 - jitter, not security


def fail(
    db: Session,
    job_id: str,
    worker_id: str,
    error: str,
    *,
    kind: str = "transient",
    retry_after_seconds: float | None = None,
    now: datetime | None = None,
) -> JobStatus:
    """kind: transient (retry with backoff), permanent (no retry), rate_limited, cancelled."""
    now = now or clock.utcnow()
    job = db.get(BackgroundJob, job_id, populate_existing=True)
    if job is None or job.locked_by != worker_id or job.status != JobStatus.running:
        db.rollback()
        raise LeaseLost(job_id)
    attempt = job.attempts
    values: dict[str, Any] = {
        "last_error": error[:2000],
        "updated_at": now,
        "lease_expires_at": None,
        "locked_by": None,
    }
    if kind == "cancelled":
        values.update(status=JobStatus.cancelled, finished_at=now)
    elif kind == "permanent":
        values.update(status=JobStatus.failed, finished_at=now)
    elif kind == "rate_limited":
        values.update(
            status=JobStatus.retrying,
            attempts=max(0, attempt - 1),
            run_after=now + timedelta(seconds=retry_after_seconds or 60.0),
        )
    elif attempt >= job.max_attempts:
        values.update(status=JobStatus.dead, finished_at=now)
    else:
        values.update(status=JobStatus.retrying, run_after=now + timedelta(seconds=backoff_seconds(attempt)))
    db.execute(update(BackgroundJob).where(BackgroundJob.id == job_id).values(**values))
    _close_run(db, job_id, attempt, str(values["status"].value), error[:2000], now)
    db.commit()
    return values["status"]  # type: ignore[no-any-return]


def reap(db: Session, now: datetime | None = None) -> int:
    """Hand on jobs whose worker stopped heartbeating. Returns how many were recovered."""
    now = now or clock.utcnow()
    stuck = db.scalars(
        select(BackgroundJob).where(BackgroundJob.status == JobStatus.running, BackgroundJob.lease_expires_at < now)
    ).all()
    recovered = 0
    for job in stuck:
        dead = job.attempts >= job.max_attempts
        res = db.execute(
            update(BackgroundJob)
            .where(
                BackgroundJob.id == job.id,
                BackgroundJob.status == JobStatus.running,
                BackgroundJob.lease_expires_at < now,
            )
            .values(
                status=JobStatus.dead if dead else JobStatus.retrying,
                locked_by=None,
                lease_expires_at=None,
                run_after=now,
                updated_at=now,
                finished_at=now if dead else None,
                last_error="Lease expired: the worker stopped or crashed",
            )
        )
        if _rowcount(res):
            _close_run(db, job.id, job.attempts, "lease_expired", "worker stopped", now)
            recovered += 1
    db.commit()
    return recovered


def cancel(db: Session, job_id: str, now: datetime | None = None) -> BackgroundJob | None:
    now = now or clock.utcnow()
    db.execute(
        update(BackgroundJob)
        .where(BackgroundJob.id == job_id, BackgroundJob.status.in_(CLAIMABLE))
        .values(status=JobStatus.cancelled, finished_at=now, updated_at=now)
    )
    db.execute(
        update(BackgroundJob)
        .where(BackgroundJob.id == job_id, BackgroundJob.status == JobStatus.running)
        .values(cancel_requested=True, updated_at=now)
    )
    db.commit()
    return db.get(BackgroundJob, job_id, populate_existing=True)


def is_cancel_requested(db: Session, job_id: str) -> bool:
    return bool(db.scalar(select(BackgroundJob.cancel_requested).where(BackgroundJob.id == job_id)))
