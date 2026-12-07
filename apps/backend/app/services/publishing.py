from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import clock
from app.config import get_settings
from app.db.models import (
    AccountStatus,
    Draft,
    DraftStatus,
    Platform,
    PublishingJob,
    PublishStatus,
    Schedule,
    ScheduleStatus,
    SocialAccount,
    User,
    Video,
)
from app.errors import Conflict, Locked, NotFound, NotImplementedYet, ValidationFailed
from app.jobs import service as jobs
from app.schemas import PublishNowIn, ScheduleIn
from app.security import crypto
from app.services.audit import audit
from app.services.media import get_draft
from app.services.settings import get_app_settings

USABLE = (AccountStatus.active, AccountStatus.expiring)
LIVE_STATUSES = (
    PublishStatus.queued,
    PublishStatus.uploading,
    PublishStatus.processing,
    PublishStatus.publishing,
    PublishStatus.published,
    PublishStatus.unknown,
)


# ---------------------------------------------------------------- accounts
def get_account(db: Session, user: User, account_id: str) -> SocialAccount:
    acc = db.scalar(select(SocialAccount).where(SocialAccount.id == account_id, SocialAccount.user_id == user.id))
    if acc is None:
        raise NotFound("Account not found")
    return acc


def connect_account(db: Session, user: User, platform: Platform) -> SocialAccount:
    """Real OAuth arrives with the publishing milestone. Until then only demo accounts can be created."""
    if not get_settings().demo_accounts:
        raise NotImplementedYet(
            "Connecting real Instagram/YouTube accounts needs OAuth, which is not built yet. "
            "Set DEMO_ACCOUNTS=true to create a demo account for trying the app.",
            code="oauth_not_configured",
        )
    if db.scalar(select(SocialAccount).where(SocialAccount.user_id == user.id, SocialAccount.platform == platform)):
        raise Conflict(f"A {platform.value} account is already connected", code="already_connected")
    acc = SocialAccount(
        user_id=user.id,
        platform=platform,
        is_demo=True,
        account_name=f"Demo {platform.value.title()} account",
        external_account_id=f"demo-{user.id[:8]}-{platform.value}",
        token_expires_at=clock.utcnow() + timedelta(days=60),
        status=AccountStatus.active,
    )
    db.add(acc)
    db.flush()
    acc.access_token_encrypted = crypto.encrypt("demo-access-token", aad=acc.id)
    audit(db, "social.connected", user_id=user.id, entity_type="social_account", entity_id=acc.id, demo=True)
    db.commit()
    return acc


def disconnect_account(db: Session, user: User, account_id: str) -> None:
    acc = get_account(db, user, account_id)
    for sched in db.scalars(
        select(Schedule).where(Schedule.social_account_id == acc.id, Schedule.status == ScheduleStatus.pending)
    ):
        sched.status = ScheduleStatus.cancelled
        sched.note = "Account disconnected"
    audit(db, "social.disconnected", user_id=user.id, entity_type="social_account", entity_id=acc.id)
    db.delete(acc)
    db.commit()


# ---------------------------------------------------------------- guards shared by schedule + publish
def check_publishable(db: Session, draft: Draft, account: SocialAccount) -> None:
    video = db.get(Video, draft.video_id)
    if draft.status != DraftStatus.approved or video is None:
        raise Conflict("Only approved drafts can be published", code="not_approved")
    if draft.approved_content_hash != draft.content_hash(video.content_sha256):
        raise Conflict("The draft changed after approval. Approve it again.", code="approval_stale")
    if account.effective_status not in USABLE:
        raise Conflict("This account needs to be reconnected first", code="account_unavailable")


def daily_count(db: Session, platform: Platform) -> int:
    start = clock.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        db.scalar(
            select(func.count())
            .select_from(PublishingJob)
            .where(
                PublishingJob.platform == platform,
                PublishingJob.created_at >= start,
                PublishingJob.status.in_(LIVE_STATUSES),
            )
        )
        or 0
    )


# ---------------------------------------------------------------- schedules
def create_schedule(db: Session, user: User, body: ScheduleIn) -> Schedule:
    draft = get_draft(db, user, body.draft_id)
    account = get_account(db, user, body.social_account_id)
    check_publishable(db, draft, account)
    if body.scheduled_at <= clock.utcnow():
        raise ValidationFailed("Scheduled time must be in the future", code="validation_error")
    sched = Schedule(
        user_id=user.id,
        draft_id=draft.id,
        social_account_id=account.id,
        scheduled_at=body.scheduled_at,
        timezone=body.timezone,
        status=ScheduleStatus.pending,
    )
    db.add(sched)
    audit(
        db,
        "schedule.created",
        user_id=user.id,
        entity_type="draft",
        entity_id=draft.id,
        at=body.scheduled_at.isoformat(),
    )
    db.commit()
    return sched


def cancel_schedule(db: Session, user: User, schedule_id: str) -> None:
    sched = db.scalar(select(Schedule).where(Schedule.id == schedule_id, Schedule.user_id == user.id))
    if sched is None:
        raise NotFound("Schedule not found")
    if sched.status != ScheduleStatus.pending:
        raise Conflict("Only pending schedules can be cancelled", code="invalid_state")
    sched.status = ScheduleStatus.cancelled
    db.commit()


# ---------------------------------------------------------------- publishing
def _create_job(
    db: Session, user: User, draft: Draft, account: SocialAccount, schedule_id: str | None = None
) -> PublishingJob:
    now = clock.utcnow()
    job = PublishingJob(
        user_id=user.id,
        draft_id=draft.id,
        schedule_id=schedule_id,
        social_account_id=account.id,
        platform=account.platform,
        title=draft.title,
        status=PublishStatus.queued,
        attempts=0,
        dry_run=True,
        created_at=now,
        updated_at=now,
    )
    db.add(job)
    db.flush()
    jobs.enqueue(
        db,
        f"PUBLISH_{account.platform.value.upper()}",
        {"publishing_job_id": job.id},
        dedupe_key=f"publish:{job.id}",
        commit=False,
        max_attempts=3,
    )
    return job


def publish_now(db: Session, user: User, body: PublishNowIn) -> PublishingJob:
    settings = get_app_settings(db)
    if settings["publishing_paused"]:
        raise Locked("Publishing is paused. Resume it first.", code="publishing_paused")
    draft = get_draft(db, user, body.draft_id)
    account = get_account(db, user, body.social_account_id)
    check_publishable(db, draft, account)
    duplicate = db.scalar(
        select(PublishingJob.id).where(
            PublishingJob.draft_id == draft.id,
            PublishingJob.social_account_id == account.id,
            PublishingJob.status.in_(LIVE_STATUSES),
        )
    )
    if duplicate:
        raise Conflict("This draft is already published or in progress for that account", code="duplicate")
    if daily_count(db, account.platform) >= settings["daily_publish_cap"]:
        raise Conflict(
            f"Daily limit of {settings['daily_publish_cap']} posts reached for {account.platform.value}",
            code="daily_cap_reached",
        )
    job = _create_job(db, user, draft, account)
    audit(db, "publish.requested", user_id=user.id, entity_type="publishing_job", entity_id=job.id, dry_run=True)
    db.commit()
    return job


def retry_publishing(db: Session, user: User, job_id: str) -> PublishingJob:
    job = db.scalar(select(PublishingJob).where(PublishingJob.id == job_id, PublishingJob.user_id == user.id))
    if job is None:
        raise NotFound("Publishing job not found")
    if job.status not in (PublishStatus.failed, PublishStatus.unknown, PublishStatus.blocked):
        raise Conflict("Only failed, blocked or unknown jobs can be retried", code="invalid_state")
    if get_app_settings(db)["publishing_paused"]:
        raise Locked("Publishing is paused. Resume it first.", code="publishing_paused")
    job.status, job.error_message, job.updated_at = PublishStatus.queued, None, clock.utcnow()
    jobs.enqueue(
        db,
        f"PUBLISH_{job.platform.value.upper()}",
        {"publishing_job_id": job.id},
        dedupe_key=f"publish:{job.id}",
        commit=False,
        max_attempts=3,
    )
    audit(db, "publish.retry", user_id=user.id, entity_type="publishing_job", entity_id=job.id)
    db.commit()
    return job


def create_job_for_schedule(db: Session, sched: Schedule) -> PublishingJob:
    user = db.get(User, sched.user_id)
    assert user is not None
    return _create_job(db, user, sched.draft, sched.account, schedule_id=sched.id)


def settings_snapshot(db: Session) -> dict[str, Any]:
    return get_app_settings(db)
