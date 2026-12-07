"""All tables. Types are SQLite-friendly: TEXT ids, JSON stored as text, UTC timestamps,
and CHECK constraints instead of native enums."""

import enum
import hashlib
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, TimestampMixin, UTCDateTime


class Str(enum.StrEnum):
    pass


class Platform(Str):
    instagram = "instagram"
    youtube = "youtube"


class IdeaStatus(Str):
    new = "new"
    saved = "saved"
    dismissed = "dismissed"
    scripted = "scripted"


class ScriptStatus(Str):
    generated = "generated"
    edited = "edited"
    approved = "approved"


class VideoStatus(Str):
    queued = "queued"
    rendering = "rendering"
    ready = "ready"
    failed = "failed"


class DraftStatus(Str):
    pending_review = "pending_review"
    approved = "approved"
    rejected = "rejected"


class AccountStatus(Str):
    active = "active"
    expiring = "expiring"
    needs_reauth = "needs_reauth"
    disabled = "disabled"


class ScheduleStatus(Str):
    pending = "pending"
    published = "published"
    cancelled = "cancelled"
    failed = "failed"


class PublishStatus(Str):
    queued = "queued"
    uploading = "uploading"
    processing = "processing"
    publishing = "publishing"
    published = "published"
    failed = "failed"
    unknown = "unknown"
    blocked = "blocked"


class JobStatus(Str):
    pending = "pending"
    running = "running"
    retrying = "retrying"
    succeeded = "succeeded"
    failed = "failed"
    dead = "dead"
    cancelled = "cancelled"


def enum_col(e: type[enum.StrEnum], name: str) -> Enum:
    return Enum(
        e,
        name=name,
        native_enum=False,
        length=32,
        create_constraint=True,
        values_callable=lambda x: [m.value for m in x],
    )


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RefreshToken(IdMixin, Base):
    __tablename__ = "refresh_tokens"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    family_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    replaced_by: Mapped[str | None] = mapped_column(String(36))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class AuditLog(IdMixin, Base):
    __tablename__ = "audit_logs"
    user_id: Mapped[str | None] = mapped_column(String(36), index=True)
    action: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(64))
    entity_id: Mapped[str | None] = mapped_column(String(36))
    ip: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)


class AppSetting(Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class TrendIdea(IdMixin, TimestampMixin, Base):
    __tablename__ = "trend_ideas"
    __table_args__ = (UniqueConstraint("user_id", "source_url_hash", name="uq_idea_user_url"),)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    source_type: Mapped[str] = mapped_column(String(32), default="manual")
    source_url: Mapped[str] = mapped_column(Text, default="")
    source_url_hash: Mapped[str | None] = mapped_column(String(64))
    relevance_score: Mapped[float] = mapped_column(Float, default=0.0)
    performance_score: Mapped[float] = mapped_column(Float, default=0.0)
    score_details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[IdeaStatus] = mapped_column(enum_col(IdeaStatus, "ck_idea_status"), default=IdeaStatus.new)


class ContentScript(IdMixin, TimestampMixin, Base):
    __tablename__ = "content_scripts"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    idea_id: Mapped[str | None] = mapped_column(ForeignKey("trend_ideas.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    hook: Mapped[str] = mapped_column(Text, default="")
    body: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    call_to_action: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[str] = mapped_column(String(16), default="en")
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    style: Mapped[str] = mapped_column(String(32), default="educational")
    provider: Mapped[str] = mapped_column(String(64), default="")
    model: Mapped[str] = mapped_column(String(128), default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[ScriptStatus] = mapped_column(
        enum_col(ScriptStatus, "ck_script_status"), default=ScriptStatus.generated
    )


class AiGenerationRun(IdMixin, Base):
    __tablename__ = "ai_generation_runs"
    user_id: Mapped[str | None] = mapped_column(String(36), index=True)
    task: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(128), default="")
    prompt_hash: Mapped[str] = mapped_column(String(64), default="")
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=1)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    entity_type: Mapped[str | None] = mapped_column(String(64))
    entity_id: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Video(IdMixin, TimestampMixin, Base):
    __tablename__ = "generated_videos"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    script_id: Mapped[str] = mapped_column(ForeignKey("content_scripts.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    template: Mapped[str] = mapped_column(String(64), default="educational_vertical")
    resolution: Mapped[str] = mapped_column(String(16), default="1080x1920")
    voice: Mapped[str] = mapped_column(String(64), default="default")
    caption_style: Mapped[str] = mapped_column(String(32), default="animated")
    status: Mapped[VideoStatus] = mapped_column(enum_col(VideoStatus, "ck_video_status"), default=VideoStatus.queued)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    storage_key: Mapped[str | None] = mapped_column(Text)
    thumbnail_key: Mapped[str | None] = mapped_column(Text)
    content_sha256: Mapped[str | None] = mapped_column(String(64))
    render_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    validated_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    error: Mapped[str | None] = mapped_column(Text)

    @property
    def has_media(self) -> bool:
        return self.storage_key is not None


class Draft(IdMixin, TimestampMixin, Base):
    __tablename__ = "drafts"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("generated_videos.id", ondelete="CASCADE"), unique=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    caption: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[DraftStatus] = mapped_column(
        enum_col(DraftStatus, "ck_draft_status"), default=DraftStatus.pending_review
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    approved_content_hash: Mapped[str | None] = mapped_column(String(64))

    def content_hash(self, video_sha: str | None) -> str:
        """Approval is bound to exactly this video and this text."""
        raw = "\x1f".join([video_sha or "", self.title, self.caption])
        return hashlib.sha256(raw.encode()).hexdigest()


class SocialAccount(IdMixin, TimestampMixin, Base):
    __tablename__ = "social_accounts"
    __table_args__ = (UniqueConstraint("platform", "external_account_id", name="uq_social_external"),)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    platform: Mapped[Platform] = mapped_column(enum_col(Platform, "ck_platform"))
    account_name: Mapped[str] = mapped_column(String(200), nullable=False)
    external_account_id: Mapped[str] = mapped_column(String(200), nullable=False)
    access_token_encrypted: Mapped[str | None] = mapped_column(Text)
    refresh_token_encrypted: Mapped[str | None] = mapped_column(Text)
    token_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    status: Mapped[AccountStatus] = mapped_column(
        enum_col(AccountStatus, "ck_account_status"), default=AccountStatus.active
    )
    needs_reauth_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)

    @property
    def effective_status(self) -> AccountStatus:
        """Active accounts whose connection ends within 10 days are shown as expiring."""
        from datetime import timedelta

        from app import clock

        if (
            self.status == AccountStatus.active
            and self.token_expires_at
            and self.token_expires_at < clock.utcnow() + timedelta(days=10)
        ):
            return AccountStatus.expiring
        return self.status


class Schedule(IdMixin, TimestampMixin, Base):
    __tablename__ = "posting_schedules"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    draft_id: Mapped[str] = mapped_column(ForeignKey("drafts.id", ondelete="CASCADE"), index=True)
    social_account_id: Mapped[str] = mapped_column(ForeignKey("social_accounts.id", ondelete="CASCADE"))
    scheduled_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    status: Mapped[ScheduleStatus] = mapped_column(
        enum_col(ScheduleStatus, "ck_schedule_status"), default=ScheduleStatus.pending
    )
    note: Mapped[str | None] = mapped_column(Text)
    draft: Mapped[Draft] = relationship(lazy="joined")
    account: Mapped[SocialAccount] = relationship(lazy="joined")

    @property
    def draft_title(self) -> str:
        return self.draft.title

    @property
    def platform(self) -> Platform:
        return self.account.platform


class PublishingJob(IdMixin, Base):
    __tablename__ = "publishing_jobs"
    __table_args__ = (
        # One live post per draft and account. Retries reuse the same row, so no duplicate posts.
        Index(
            "uq_publish_active",
            "draft_id",
            "social_account_id",
            unique=True,
            sqlite_where=text("status NOT IN ('failed','blocked')"),
        ),
    )
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    draft_id: Mapped[str] = mapped_column(ForeignKey("drafts.id", ondelete="CASCADE"), index=True)
    schedule_id: Mapped[str | None] = mapped_column(
        ForeignKey("posting_schedules.id", ondelete="SET NULL"), unique=True
    )
    # Keep publishing history even if the account is later disconnected.
    social_account_id: Mapped[str | None] = mapped_column(ForeignKey("social_accounts.id", ondelete="SET NULL"))
    platform: Mapped[Platform] = mapped_column(enum_col(Platform, "ck_pub_platform"))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[PublishStatus] = mapped_column(
        enum_col(PublishStatus, "ck_publish_status"), default=PublishStatus.queued
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    external_post_id: Mapped[str | None] = mapped_column(String(200))
    error_message: Mapped[str | None] = mapped_column(Text)
    dry_run: Mapped[bool] = mapped_column(Boolean, default=True)
    platform_state: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class BackgroundJob(IdMixin, Base):
    __tablename__ = "background_jobs"
    __table_args__ = (
        Index("ix_jobs_claim", "status", "run_after", "priority"),
        Index(
            "uq_jobs_dedupe",
            "dedupe_key",
            unique=True,
            sqlite_where=text("dedupe_key IS NOT NULL AND status IN ('pending','running','retrying')"),
        ),
    )
    job_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[JobStatus] = mapped_column(enum_col(JobStatus, "ck_job_status"), default=JobStatus.pending)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    run_after: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5)
    locked_by: Mapped[str | None] = mapped_column(String(64))
    locked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    heartbeat_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    dedupe_key: Mapped[str | None] = mapped_column(String(200))
    correlation_id: Mapped[str | None] = mapped_column(String(64))
    workflow_id: Mapped[str | None] = mapped_column(String(36), index=True)
    parent_job_id: Mapped[str | None] = mapped_column(String(36))
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    last_error: Mapped[str | None] = mapped_column(Text)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class JobRun(IdMixin, Base):
    __tablename__ = "job_runs"
    job_id: Mapped[str] = mapped_column(ForeignKey("background_jobs.id", ondelete="CASCADE"), index=True)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    worker_id: Mapped[str] = mapped_column(String(64), nullable=False)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    outcome: Mapped[str | None] = mapped_column(String(32))
    error: Mapped[str | None] = mapped_column(Text)
