"""The worker process: claims jobs, runs handlers, keeps leases alive, runs the scheduler.

Run with:  python -m app.workers.runner
"""

import os
import signal
import socket
import threading
import time
import uuid
from contextlib import contextmanager
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db.base import get_session_factory
from app.errors import AppError
from app.jobs import service as jobs
from app.jobs.errors import JobCancelled, LeaseLost, PermanentError, RateLimited, TransientError
from app.logging import configure_logging, get_logger
from app.workers import scheduler
from app.workers.context import Handler, JobContext
from app.workers.handlers import CONCURRENCY_LIMITS, HANDLERS

log = get_logger("worker")


class Worker:
    def __init__(
        self,
        handlers: dict[str, Handler] | None = None,
        session_factory: sessionmaker[Session] | None = None,
        worker_id: str | None = None,
        lease_seconds: int | None = None,
        limits: dict[str, int] | None = None,
    ) -> None:
        s = get_settings()
        self.handlers = handlers if handlers is not None else HANDLERS
        self.sf = session_factory or get_session_factory()
        self.worker_id = worker_id or f"{socket.gethostname()}-{os.getpid()}-{uuid.uuid4().hex[:6]}"
        self.lease = lease_seconds or s.job_lease_seconds
        self.poll = s.job_poll_seconds
        self.limits = limits if limits is not None else CONCURRENCY_LIMITS
        self.scheduler_interval = s.scheduler_interval_seconds
        self._last_reap = 0.0
        self._last_tick = 0.0

    @contextmanager
    def _session(self):  # type: ignore[no-untyped-def]
        with self.sf() as db:
            yield db

    # ------------------------------------------------------------ one pass
    def run_once(self) -> bool:
        """Do one unit of work. Returns True if a job ran."""
        now = time.monotonic()
        if now - self._last_reap > 10:
            self._last_reap = now
            with self._session() as db:
                if n := jobs.reap(db):
                    log.warning("reaped_jobs", count=n)
        if now - self._last_tick > self.scheduler_interval:
            self._last_tick = now
            with self._session() as db:
                scheduler.tick(db)
        with self._session() as db:
            job = jobs.claim(db, self.worker_id, list(self.handlers), self.lease, limits=self.limits)
            if job is None:
                return False
            job_id, job_type, payload, attempt = job.id, job.job_type, dict(job.payload), job.attempts
        self._execute(job_id, job_type, payload, attempt)
        return True

    # ------------------------------------------------------------ execution
    def _execute(self, job_id: str, job_type: str, payload: dict[str, Any], attempt: int) -> None:
        stop = threading.Event()
        lost = threading.Event()

        def beat() -> None:
            while not stop.wait(self.lease / 3):
                try:
                    with self._session() as db:
                        if not jobs.heartbeat(db, job_id, self.worker_id, self.lease):
                            lost.set()
                            return
                except Exception as exc:
                    log.warning("heartbeat_failed", job_id=job_id, error=repr(exc))

        thread = threading.Thread(target=beat, daemon=True)
        thread.start()
        ctx = JobContext(job_id, job_type, payload, attempt, self.worker_id, self._session)
        log.info("job_started", job_id=job_id, job_type=job_type, attempt=attempt)
        try:
            result = self.handlers[job_type](ctx)
            outcome: tuple[str, str, float | None] = ("ok", "", None)
        except JobCancelled as exc:
            outcome = ("cancelled", str(exc), None)
            result = None
        except RateLimited as exc:
            outcome, result = ("rate_limited", str(exc), exc.retry_after_seconds), None
        except PermanentError as exc:
            outcome, result = ("permanent", str(exc), None), None
        except (TransientError, AppError) as exc:
            outcome, result = ("transient", str(getattr(exc, "detail", exc)), None), None
        except Exception as exc:
            log.error("job_crashed", job_id=job_id, error=repr(exc))
            outcome, result = ("transient", f"{type(exc).__name__}: {exc}", None), None
        finally:
            stop.set()
            thread.join(timeout=2)
        try:
            with self._session() as db:
                kind, message, retry_after = outcome
                if kind == "ok":
                    jobs.complete(db, job_id, self.worker_id, result)
                else:
                    jobs.fail(db, job_id, self.worker_id, message, kind=kind, retry_after_seconds=retry_after)
            log.info("job_finished", job_id=job_id, outcome=outcome[0])
        except LeaseLost:
            log.warning("lease_lost", job_id=job_id, note="another worker took over; result discarded")

    # ------------------------------------------------------------ loop
    def run_forever(self, stop: threading.Event) -> None:
        log.info("worker_started", worker_id=self.worker_id, job_types=list(self.handlers))
        while not stop.is_set():
            try:
                if not self.run_once():
                    stop.wait(self.poll)
            except Exception as exc:
                log.error("worker_loop_error", error=repr(exc))
                stop.wait(self.poll * 3)
        log.info("worker_stopped", worker_id=self.worker_id)


def main() -> None:
    configure_logging(get_settings().app_env)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    Worker().run_forever(stop)


if __name__ == "__main__":
    main()
