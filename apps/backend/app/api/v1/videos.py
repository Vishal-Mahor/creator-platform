from fastapi import APIRouter, status
from sqlalchemy import select

from app.db.models import Video
from app.deps import CurrentUser, DbSession
from app.errors import NotFound
from app.pagination import Pagination, paginate
from app.schemas import Page, RenderIn, VideoOut
from app.services import media

router = APIRouter(prefix="/videos", tags=["videos"])


@router.get("", response_model=Page[VideoOut])
def list_videos(user: CurrentUser, db: DbSession, page: Pagination) -> Page[VideoOut]:
    rows, nxt = paginate(db, select(Video).where(Video.user_id == user.id), Video, page)
    return Page[VideoOut](items=[VideoOut.model_validate(r) for r in rows], next_cursor=nxt)


@router.post("/generate", response_model=VideoOut, status_code=status.HTTP_202_ACCEPTED)
def generate(body: RenderIn, user: CurrentUser, db: DbSession) -> object:
    return media.start_render(db, user, body)


@router.get("/{video_id}", response_model=VideoOut)
def get_video(video_id: str, user: CurrentUser, db: DbSession) -> object:
    return media.get_video(db, user, video_id)


@router.get("/{video_id}/stream")
def stream(video_id: str, user: CurrentUser, db: DbSession) -> None:
    media.get_video(db, user, video_id)
    raise NotFound(
        "This render is a placeholder with no media file yet. Real video arrives with the renderer milestone.",
        code="no_media",
    )
