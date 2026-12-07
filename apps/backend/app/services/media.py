import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.db.models import ContentScript, Draft, DraftStatus, User, Video, VideoStatus
from app.errors import Conflict, NotFound
from app.jobs import service as jobs
from app.schemas import DraftPatch, RenderIn
from app.services.audit import audit
from app.services.content import get_script


# ---------------------------------------------------------------- videos
def start_render(db: Session, user: User, body: RenderIn) -> Video:
    script = get_script(db, user, body.script_id)
    video = Video(
        user_id=user.id,
        script_id=script.id,
        title=script.title,
        template=body.template,
        resolution=body.resolution,
        voice=body.voice,
        caption_style=body.caption_style,
        status=VideoStatus.queued,
        progress=0,
        render_config={"script_version": script.version},
    )
    db.add(video)
    db.flush()
    jobs.enqueue(
        db, "RENDER_VIDEO", {"video_id": video.id}, dedupe_key=f"render:{video.id}", commit=False, max_attempts=3
    )
    db.commit()
    return video


def get_video(db: Session, user: User, video_id: str) -> Video:
    video = db.scalar(select(Video).where(Video.id == video_id, Video.user_id == user.id))
    if video is None:
        raise NotFound("Video not found")
    return video


def script_fingerprint(script: ContentScript, video: Video) -> str:
    """Stable hash of everything that makes up the video, used to bind approval to content."""
    canonical = json.dumps(
        {
            "title": script.title,
            "hook": script.hook,
            "body": script.body,
            "cta": script.call_to_action,
            "template": video.template,
            "voice": video.voice,
            "captions": video.caption_style,
            "resolution": video.resolution,
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def default_caption(script: ContentScript) -> str:
    return f"{script.title}\n\n{script.hook}\n\n#coding #softwareengineering"


# ---------------------------------------------------------------- drafts
def get_draft(db: Session, user: User, draft_id: str) -> Draft:
    draft = db.scalar(select(Draft).where(Draft.id == draft_id, Draft.user_id == user.id))
    if draft is None:
        raise NotFound("Draft not found")
    return draft


def update_draft(db: Session, user: User, draft_id: str, patch: DraftPatch) -> Draft:
    draft = get_draft(db, user, draft_id)
    changed = False
    for key, value in patch.model_dump(exclude_none=True).items():
        if getattr(draft, key) != value:
            setattr(draft, key, value)
            changed = True
    if changed and draft.status == DraftStatus.approved:
        # Approval belongs to exactly the content that was approved.
        draft.status = DraftStatus.pending_review
        draft.approved_at = None
        draft.approved_content_hash = None
        audit(db, "draft.approval_invalidated", user_id=user.id, entity_type="draft", entity_id=draft.id)
    db.commit()
    return draft


def approve_draft(db: Session, user: User, draft_id: str) -> Draft:
    draft = get_draft(db, user, draft_id)
    video = db.get(Video, draft.video_id)
    if video is None or video.status != VideoStatus.ready or video.validated_at is None:
        raise Conflict("The video is not ready or has not passed validation", code="video_not_ready")
    draft.status = DraftStatus.approved
    draft.approved_at = clock.utcnow()
    draft.rejection_reason = None
    draft.approved_content_hash = draft.content_hash(video.content_sha256)
    audit(db, "draft.approved", user_id=user.id, entity_type="draft", entity_id=draft.id)
    db.commit()
    return draft


def reject_draft(db: Session, user: User, draft_id: str, reason: str) -> Draft:
    draft = get_draft(db, user, draft_id)
    draft.status = DraftStatus.rejected
    draft.rejection_reason = reason.strip()
    draft.approved_at = None
    draft.approved_content_hash = None
    audit(db, "draft.rejected", user_id=user.id, entity_type="draft", entity_id=draft.id, reason=reason.strip())
    db.commit()
    return draft
