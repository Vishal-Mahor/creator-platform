from fastapi import APIRouter
from sqlalchemy import select

from app.db.models import ContentScript
from app.deps import CurrentUser, DbSession
from app.pagination import Pagination, paginate
from app.schemas import GenerateScriptIn, Page, ScriptOut, ScriptPatch
from app.services import content

router = APIRouter(prefix="/scripts", tags=["scripts"])


@router.get("", response_model=Page[ScriptOut])
def list_scripts(user: CurrentUser, db: DbSession, page: Pagination) -> Page[ScriptOut]:
    rows, nxt = paginate(db, select(ContentScript).where(ContentScript.user_id == user.id), ContentScript, page)
    return Page[ScriptOut](items=[ScriptOut.model_validate(r) for r in rows], next_cursor=nxt)


@router.post("/generate", response_model=ScriptOut, status_code=201)
def generate(body: GenerateScriptIn, user: CurrentUser, db: DbSession) -> object:
    """Synchronous for now: the request waits for the model. Moves to a background job later."""
    return content.generate_script(db, user, body)


@router.get("/{script_id}", response_model=ScriptOut)
def get_script(script_id: str, user: CurrentUser, db: DbSession) -> object:
    return content.get_script(db, user, script_id)


@router.put("/{script_id}", response_model=ScriptOut)
def update(script_id: str, body: ScriptPatch, user: CurrentUser, db: DbSession) -> object:
    return content.update_script(db, user, script_id, body)


@router.post("/{script_id}/regenerate", response_model=ScriptOut)
def regenerate(script_id: str, user: CurrentUser, db: DbSession) -> object:
    return content.regenerate_script(db, user, script_id)
