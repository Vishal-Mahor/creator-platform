from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.jobs import service as jobs
from app.jobs.errors import JobCancelled


@dataclass
class JobContext:
    job_id: str
    job_type: str
    payload: dict[str, Any]
    attempt: int
    worker_id: str
    session: Callable[[], AbstractContextManager[Session]]

    def check_cancelled(self) -> None:
        with self.session() as db:
            if jobs.is_cancel_requested(db, self.job_id):
                raise JobCancelled("Cancelled by user")


Handler = Callable[[JobContext], dict[str, Any] | None]
