import threading
from datetime import timedelta

import pytest
from sqlalchemy import select

from app import clock
from app.db.base import get_session_factory
from app.db.models import BackgroundJob, JobRun, JobStatus
from app.jobs import service as q
from app.jobs.errors import LeaseLost

TYPES = ["A", "B"]


def claim(db, worker="w1", **kw):
    return q.claim(db, worker, TYPES, 60, **kw)


def test_only_due_jobs_are_claimed_and_priority_wins(db) -> None:
    now = clock.utcnow()
    q.enqueue(db, "A", {"n": "later"}, run_after=now + timedelta(hours=1))
    q.enqueue(db, "A", {"n": "low"})
    q.enqueue(db, "A", {"n": "high"}, priority=5)
    first = claim(db)
    assert first.payload["n"] == "high" and first.status == JobStatus.running and first.attempts == 1
    assert claim(db).payload["n"] == "low"
    assert claim(db) is None  # the remaining job is not due yet


def test_unlisted_job_types_are_ignored(db) -> None:
    q.enqueue(db, "OTHER", {})
    assert claim(db) is None


def test_dedupe_returns_the_active_job(db) -> None:
    a = q.enqueue(db, "A", dedupe_key="same")
    b = q.enqueue(db, "A", dedupe_key="same")
    assert a.id == b.id
    claimed = claim(db)
    q.complete(db, claimed.id, "w1")
    assert q.enqueue(db, "A", dedupe_key="same").id != a.id  # finished jobs do not block a new one


def test_many_workers_never_claim_the_same_job(db) -> None:
    for i in range(30):
        q.enqueue(db, "A", {"i": i})
    claimed: list[str] = []
    lock = threading.Lock()

    def work(name: str) -> None:
        with get_session_factory()() as s:
            while (job := q.claim(s, name, TYPES, 60)) is not None:
                with lock:
                    claimed.append(job.id)

    threads = [threading.Thread(target=work, args=(f"w{i}",)) for i in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(claimed) == 30 and len(set(claimed)) == 30


def test_complete_records_result_and_run_history(db) -> None:
    q.enqueue(db, "A", {})
    job = claim(db)
    q.complete(db, job.id, "w1", {"ok": True})
    db.expire_all()
    assert db.get(BackgroundJob, job.id).status == JobStatus.succeeded
    assert db.get(BackgroundJob, job.id).result == {"ok": True}
    run = db.scalar(select(JobRun).where(JobRun.job_id == job.id))
    assert run.outcome == "succeeded" and run.finished_at is not None


def test_a_stale_worker_cannot_complete_a_job_it_lost(db) -> None:
    q.enqueue(db, "A", {})
    job = claim(db, "old")
    later = clock.utcnow() + timedelta(minutes=5)
    q.reap(db, now=later)  # lease expired, job handed on
    assert claim(db, "new", now=later).id == job.id
    with pytest.raises(LeaseLost):
        q.complete(db, job.id, "old", {"stale": True})
    with pytest.raises(LeaseLost):
        q.fail(db, job.id, "old", "boom")
    q.complete(db, job.id, "new", {"fresh": True})


def test_transient_failures_retry_with_backoff_then_die(db) -> None:
    q.enqueue(db, "A", {}, max_attempts=2)
    job = claim(db)
    assert q.fail(db, job.id, "w1", "net") == JobStatus.retrying
    db.expire_all()
    assert db.get(BackgroundJob, job.id).run_after > clock.utcnow()
    assert claim(db) is None  # still backing off
    later = clock.utcnow() + timedelta(hours=2)
    job = claim(db, now=later)
    assert job.attempts == 2
    assert q.fail(db, job.id, "w1", "net again") == JobStatus.dead


def test_permanent_failure_is_not_retried(db) -> None:
    q.enqueue(db, "A", {})
    job = claim(db)
    assert q.fail(db, job.id, "w1", "bad input", kind="permanent") == JobStatus.failed
    assert claim(db, now=clock.utcnow() + timedelta(days=1)) is None


def test_rate_limit_does_not_use_up_an_attempt(db) -> None:
    q.enqueue(db, "A", {}, max_attempts=1)
    job = claim(db)
    q.fail(db, job.id, "w1", "429", kind="rate_limited", retry_after_seconds=30)
    db.expire_all()
    assert db.get(BackgroundJob, job.id).attempts == 0
    again = claim(db, now=clock.utcnow() + timedelta(seconds=31))
    assert again is not None and again.attempts == 1


def test_reaper_recovers_crashed_jobs_and_kills_exhausted_ones(db) -> None:
    q.enqueue(db, "A", {}, max_attempts=1)
    q.enqueue(db, "A", {}, max_attempts=3)
    claim(db), claim(db)
    assert q.reap(db) == 0  # leases are still valid
    assert q.reap(db, now=clock.utcnow() + timedelta(minutes=5)) == 2
    statuses = sorted(j.status.value for j in db.scalars(select(BackgroundJob)))
    assert statuses == ["dead", "retrying"]


def test_heartbeat_extends_the_lease_only_for_the_owner(db) -> None:
    q.enqueue(db, "A", {})
    job = claim(db)
    assert q.heartbeat(db, job.id, "w1", 600)
    assert not q.heartbeat(db, job.id, "intruder", 600)
    assert q.reap(db, now=clock.utcnow() + timedelta(minutes=5)) == 0


def test_cancel_pending_immediately_and_running_cooperatively(db) -> None:
    pending = q.enqueue(db, "A", {})
    assert q.cancel(db, pending.id).status == JobStatus.cancelled
    q.enqueue(db, "A", {})
    running = claim(db)
    q.cancel(db, running.id)
    assert q.is_cancel_requested(db, running.id)
    assert q.fail(db, running.id, "w1", "cancelled", kind="cancelled") == JobStatus.cancelled


def test_per_type_concurrency_limit(db) -> None:
    q.enqueue(db, "A", {"n": 1})
    q.enqueue(db, "A", {"n": 2})
    q.enqueue(db, "B", {"n": 3})
    assert claim(db, limits={"A": 1}).job_type == "A"
    second = claim(db, limits={"A": 1})
    assert second.job_type == "B"  # a second A would exceed the limit, so B is taken instead
