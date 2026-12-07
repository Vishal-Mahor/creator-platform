from fastapi import APIRouter

from app.deps import CurrentUser, DbSession
from app.schemas import SettingsOut, SettingsPatch
from app.services import settings as svc

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
def read_settings(_: CurrentUser, db: DbSession) -> dict[str, object]:
    return svc.get_app_settings(db)


@router.put("", response_model=SettingsOut)
def update_settings(body: SettingsPatch, user: CurrentUser, db: DbSession) -> dict[str, object]:
    patch = body.model_dump(exclude_none=True)
    return svc.update_app_settings(db, patch, user.id)
