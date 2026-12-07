"""Turns due schedules into publishing jobs. Runs inside the worker process."""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.db.models import PublishingJob, Schedule, ScheduleStatus
from app.logging import get_logger
from app.services.publishing import create_job_for_schedule, daily_count
from app.services.settings import get_app_settings

log = get_logger("scheduler")


def tick(db: Session, now: datetime | None = None) -> dict[str, int]:
    now = now or clock.utcnow()
    stats = {"enqueued": 0, "missed": 0, "waiting": 0}
    settings = get_app_settings(db)
    if settings["publishing_paused"]:
        return stats  # nothing goes out while paused; due posts stay pending
    grace = timedelta(minutes=settings["grace_window_minutes"])
    due = (
        db.scalars(select(Schedule).where(Schedule.status == ScheduleStatus.pending, Schedule.scheduled_at <= now))
        .unique()
        .all()
    )
    for sched in due:
        if db.scalar(select(PublishingJob.id).where(PublishingJob.schedule_id == sched.id)):
            continue  # already handed to the publisher
        if now - sched.scheduled_at > grace:
            if settings["missed_policy"] == "require_confirmation":
                stats["waiting"] += 1  # stays pending and overdue until a person decides
                continue
            sched.status, sched.note = (
                ScheduleStatus.failed,
                "Missed: the scheduled time passed while publishing was unavailable",
            )
            stats["missed"] += 1
            continue
        if daily_count(db, sched.account.platform) >= settings["daily_publish_cap"]:
            stats["waiting"] += 1  # try again on a later tick
            continue
        create_job_for_schedule(db, sched)
        stats["enqueued"] += 1
    db.commit()
    if any(stats.values()):
        log.info("scheduler_tick", **stats)
    return stats
