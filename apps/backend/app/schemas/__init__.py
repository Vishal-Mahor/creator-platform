from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.db.models import (
    AccountStatus,
    DraftStatus,
    IdeaStatus,
    JobStatus,
    Platform,
    PublishStatus,
    ScheduleStatus,
    ScriptStatus,
    VideoStatus,
)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth
class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=256)


class UserOut(ORM):
    id: str
    email: str
    created_at: datetime


class AuthOut(BaseModel):
    user: UserOut
    expires_in: int


# ---- settings
class ProviderConfig(BaseModel):
    id: str
    name: str
    enabled: bool
    model: str = ""
    local: bool


class SettingsOut(BaseModel):
    publishing_paused: bool
    cloud_ai_allowed: bool
    default_provider: str
    providers: list[ProviderConfig]
    daily_publish_cap: int
    missed_policy: str
    grace_window_minutes: int


class SettingsPatch(BaseModel):
    publishing_paused: bool | None = None
    cloud_ai_allowed: bool | None = None
    default_provider: str | None = None
    providers: list[ProviderConfig] | None = None
    daily_publish_cap: int | None = Field(default=None, ge=1, le=10)
    missed_policy: str | None = Field(default=None, pattern="^(publish_if_within_grace|require_confirmation|skip)$")
    grace_window_minutes: int | None = Field(default=None, ge=0, le=720)


# ---- ideas / jobs
class IdeaOut(ORM):
    id: str
    title: str
    description: str
    source_type: str
    source_url: str
    relevance_score: float
    performance_score: float
    status: IdeaStatus
    created_at: datetime


class IdeaStatusIn(BaseModel):
    status: IdeaStatus


class DiscoverIn(BaseModel):
    sources: list[str] = Field(default_factory=lambda: ["hacker_news"])
    limit: int = Field(default=20, ge=1, le=100)


class JobOut(ORM):
    id: str
    job_type: str
    status: JobStatus
    attempts: int
    max_attempts: int
    last_error: str | None
    result: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None


class JobAccepted(BaseModel):
    job_id: str
    status: str
    status_url: str


# ---- scripts
class Scene(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    duration_seconds: int = Field(ge=1, le=60)


class ScriptOut(ORM):
    id: str
    idea_id: str | None
    title: str
    hook: str
    body: list[Scene]
    call_to_action: str
    language: str
    duration_seconds: int
    provider: str
    model: str
    version: int
    status: ScriptStatus
    created_at: datetime


class GenerateScriptIn(BaseModel):
    topic: str = Field(min_length=3, max_length=200)
    idea_id: str | None = None
    duration_seconds: int = Field(default=30, ge=10, le=90)
    style: str = Field(default="educational", max_length=32)
    language: str = Field(default="en", max_length=16)


class ScriptPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    hook: str | None = Field(default=None, max_length=600)
    body: list[Scene] | None = Field(default=None, min_length=1, max_length=20)
    call_to_action: str | None = Field(default=None, max_length=600)


# ---- videos / drafts
class RenderIn(BaseModel):
    script_id: str
    template: str = Field(default="educational_vertical", max_length=64)
    resolution: str = Field(default="1080x1920", pattern=r"^\d{3,4}x\d{3,4}$")
    voice: str = Field(default="default", max_length=64)
    caption_style: str = Field(default="animated", max_length=32)


class VideoOut(ORM):
    id: str
    script_id: str
    title: str
    template: str
    resolution: str
    voice: str
    caption_style: str
    status: VideoStatus
    progress: int
    duration_seconds: float | None
    has_media: bool
    created_at: datetime


class DraftOut(ORM):
    id: str
    video_id: str
    title: str
    caption: str
    status: DraftStatus
    rejection_reason: str | None
    approved_at: datetime | None
    created_at: datetime


class DraftPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    caption: str | None = Field(default=None, max_length=2200)


class ApproveIn(BaseModel):
    approved: bool = True


class RejectIn(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


# ---- social / schedules / publishing
class AccountOut(ORM):
    id: str
    platform: Platform
    account_name: str
    status: AccountStatus = Field(validation_alias="effective_status")
    token_expires_at: datetime | None


class ConnectOut(BaseModel):
    redirect_url: str | None = None
    account: AccountOut | None = None


class ScheduleIn(BaseModel):
    draft_id: str
    social_account_id: str
    scheduled_at: datetime
    timezone: str = "UTC"

    @field_validator("scheduled_at")
    @classmethod
    def _aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("scheduled_at must include a timezone offset (use UTC, e.g. 2026-12-10T13:00:00Z)")
        return v

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown time zone: {v}") from exc
        return v


class ScheduleOut(ORM):
    id: str
    draft_id: str
    draft_title: str
    social_account_id: str
    platform: Platform
    scheduled_at: datetime
    timezone: str
    status: ScheduleStatus


class PublishNowIn(BaseModel):
    draft_id: str
    social_account_id: str


class PublishingJobOut(ORM):
    id: str
    draft_id: str
    schedule_id: str | None
    platform: Platform
    title: str
    status: PublishStatus
    attempts: int
    external_post_id: str | None
    error_message: str | None
    dry_run: bool
    published_at: datetime | None
    updated_at: datetime


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None
