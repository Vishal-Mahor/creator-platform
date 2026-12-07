import time
from typing import Any

import httpx
from sqlalchemy import select

from app import clock
from app.config import get_settings
from app.db.models import (
    ContentScript,
    Draft,
    DraftStatus,
    PublishingJob,
    PublishStatus,
    Schedule,
    ScheduleStatus,
    SocialAccount,
    TrendIdea,
    Video,
    VideoStatus,
)
from app.errors import AppError
from app.jobs.errors import PermanentError, TransientError
from app.logging import get_logger
from app.services import media
from app.services.publishing import USABLE, check_publishable
from app.services.settings import is_paused
from app.sources import hacker_news
from app.workers.context import Handler, JobContext

log = get_logger("worker")


# ---------------------------------------------------------------- trend discovery
def discover_trends(ctx: JobContext) -> dict[str, Any]:
    user_id, limit = ctx.payload["user_id"], int(ctx.payload.get("limit", 20))
    try:
        candidates = hacker_news.fetch(limit)
    except (httpx.TransportError, httpx.HTTPStatusError) as exc:
        raise TransientError(f"Could not reach Hacker News: {exc}") from exc
    keywords = get_settings().keywords
    scored = []
    for c in candidates:
        rel, matched = hacker_news.relevance(c.title, keywords)
        if rel > 0:
            scored.append((rel, c, matched))
    scored.sort(key=lambda t: (t[0], t[1].points), reverse=True)

    added = 0
    with ctx.session() as db:
        for rel, c, matched in scored[:limit]:
            h = hacker_news.url_hash(c.url)
            exists = db.scalar(select(TrendIdea.id).where(TrendIdea.user_id == user_id, TrendIdea.source_url_hash == h))
            if exists:
                continue
            db.add(
                TrendIdea(
                    user_id=user_id,
                    title=c.title[:300],
                    description=c.description,
                    source_type=c.source_type,
                    source_url=c.url,
                    source_url_hash=h,
                    relevance_score=rel,
                    performance_score=hacker_news.performance(c.points),
                    score_details={"matched_keywords": matched, "points": c.points},
                )
            )
            added += 1
        db.commit()
    return {"fetched": len(candidates), "relevant": len(scored), "added": added}


# ---------------------------------------------------------------- video rendering
def render_video(ctx: JobContext) -> dict[str, Any]:
    """PLACEHOLDER renderer: walks through progress steps and records a content fingerprint, but
    produces no video file. The real FFmpeg pipeline replaces this in the video milestone (M4)."""
    s = get_settings()
    video_id = ctx.payload["video_id"]
    steps = 5
    with ctx.session() as db:
        video = db.get(Video, video_id)
        if video is None:
            raise PermanentError("Video no longer exists")
        if video.status == VideoStatus.ready:
            return {"already_ready": True}
        video.status, video.progress, video.error = VideoStatus.rendering, 0, None
        db.commit()
    for i in range(1, steps + 1):
        ctx.check_cancelled()
        time.sleep(s.placeholder_render_seconds / steps)
        with ctx.session() as db:
            video = db.get(Video, video_id)
            assert video is not None
            video.progress = int(i / steps * 100) if i < steps else 95
            db.commit()
    with ctx.session() as db:
        video = db.get(Video, video_id)
        assert video is not None
        script = db.get(ContentScript, video.script_id)
        if script is None:
            raise PermanentError("The script for this video was deleted")
        video.content_sha256 = media.script_fingerprint(script, video)
        video.duration_seconds = float(script.duration_seconds)
        video.render_config = {**video.render_config, "renderer": "placeholder"}
        video.validated_at = clock.utcnow()
        video.status, video.progress = VideoStatus.ready, 100
        if db.scalar(select(Draft.id).where(Draft.video_id == video.id)) is None:
            db.add(
                Draft(
                    user_id=video.user_id,
                    video_id=video.id,
                    title=video.title,
                    caption=media.default_caption(script),
                    status=DraftStatus.pending_review,
                )
            )
        db.commit()
    return {"renderer": "placeholder"}


# ---------------------------------------------------------------- publishing
def _block(db, job: PublishingJob, reason: str) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    job.status, job.error_message, job.updated_at = PublishStatus.blocked, reason, clock.utcnow()
    if job.schedule_id and (sched := db.get(Schedule, job.schedule_id)):
        sched.status, sched.note = ScheduleStatus.failed, reason
    db.commit()
    log.warning("publish_blocked", publishing_job_id=job.id, reason=reason)
    return {"blocked": reason}


def publish(ctx: JobContext) -> dict[str, Any]:
    """Dry-run publisher: walks the same state machine as a real platform adapter but posts nothing."""
    job_id = ctx.payload["publishing_job_id"]
    with ctx.session() as db:
        job = db.get(PublishingJob, job_id)
        if job is None:
            raise PermanentError("Publishing job no longer exists")
        if job.status == PublishStatus.published:
            return {"already_published": job.external_post_id}  # idempotent re-run

        # Re-check everything at execution time, not only when the job was created.
        if is_paused(db):
            return _block(db, job, "Publishing was paused before this post went out")
        draft = db.get(Draft, job.draft_id)
        account = db.get(SocialAccount, job.social_account_id) if job.social_account_id else None
        if draft is None or account is None:
            return _block(db, job, "The draft or the account no longer exists")
        try:
            check_publishable(db, draft, account)
        except AppError as exc:
            return _block(db, job, exc.detail)
        if account.effective_status not in USABLE:
            return _block(db, job, "The account needs to be reconnected")

        job.attempts += 1
        job.error_message = None
        db.commit()

    for status in (PublishStatus.uploading, PublishStatus.processing, PublishStatus.publishing):
        ctx.check_cancelled()
        with ctx.session() as db:
            j = db.get(PublishingJob, job_id)
            assert j is not None
            j.status, j.updated_at = status, clock.utcnow()
            db.commit()
        time.sleep(get_settings().placeholder_render_seconds / 10)

    with ctx.session() as db:
        j = db.get(PublishingJob, job_id)
        assert j is not None
        now = clock.utcnow()
        j.status, j.published_at, j.updated_at = PublishStatus.published, now, now
        j.external_post_id = f"dryrun_{j.id[:8]}"
        j.platform_state = {"adapter": "dryrun"}
        if j.schedule_id and (sched := db.get(Schedule, j.schedule_id)):
            sched.status = ScheduleStatus.published
        db.commit()
    return {"external_post_id": f"dryrun_{job_id[:8]}", "dry_run": True}


HANDLERS: dict[str, Handler] = {
    "DISCOVER_TRENDS": discover_trends,
    "RENDER_VIDEO": render_video,
    "PUBLISH_INSTAGRAM": publish,
    "PUBLISH_YOUTUBE": publish,
}
CONCURRENCY_LIMITS = {"RENDER_VIDEO": 1, "DISCOVER_TRENDS": 1}
