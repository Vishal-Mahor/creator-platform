import hashlib
import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.ai.prompts import SCRIPT_SYSTEM, script_prompt
from app.ai.provider import (
    AIProvider,
    GenerationRequest,
    OutputInvalid,
    ProviderError,
    ProviderUnavailable,
)
from app.ai.router import get_provider
from app.ai.schemas import ScriptDraft
from app.db.models import AiGenerationRun, ContentScript, IdeaStatus, ScriptStatus, TrendIdea, User
from app.errors import NotFound, Unavailable, ValidationFailed
from app.jobs import service as jobs
from app.schemas import DiscoverIn, GenerateScriptIn, ScriptPatch
from app.services.audit import audit


# ---------------------------------------------------------------- ideas
def get_idea(db: Session, user: User, idea_id: str) -> TrendIdea:
    idea = db.scalar(select(TrendIdea).where(TrendIdea.id == idea_id, TrendIdea.user_id == user.id))
    if idea is None:
        raise NotFound("Idea not found")
    return idea


def set_idea_status(db: Session, user: User, idea_id: str, status: IdeaStatus) -> TrendIdea:
    idea = get_idea(db, user, idea_id)
    idea.status = status
    db.commit()
    return idea


def start_discovery(db: Session, user: User, body: DiscoverIn) -> str:
    job = jobs.enqueue(
        db,
        "DISCOVER_TRENDS",
        {"user_id": user.id, "sources": body.sources, "limit": body.limit},
        dedupe_key=f"discover:{user.id}",
        max_attempts=3,
    )
    return job.id


# ---------------------------------------------------------------- scripts
def fit_durations(body: list[dict[str, Any]], target: int) -> list[dict[str, Any]]:
    """Models are bad at arithmetic. If scene times are far from the target, scale them."""
    total = sum(s["duration_seconds"] for s in body)
    if total and abs(total - target) / target > 0.25:
        scale = target / total
        body = [{**s, "duration_seconds": max(1, round(s["duration_seconds"] * scale))} for s in body]
    return body


def _generate(
    db: Session,
    user: User,
    provider: AIProvider,
    *,
    topic: str,
    duration: int,
    style: str,
    language: str,
    variation: int = 0,
    entity_id: str | None = None,
) -> ScriptDraft:
    prompt = script_prompt(topic, duration, style, language, variation)
    request = GenerationRequest(
        prompt,
        SCRIPT_SYSTEM,
        task="script",
        context={"topic": topic, "duration_seconds": duration, "variation": variation},
    )
    started = time.perf_counter()
    run = AiGenerationRun(
        user_id=user.id,
        task="script",
        provider=provider.name,
        model=provider.model,
        prompt_hash=hashlib.sha256(prompt.encode()).hexdigest(),
        outcome="error",
        entity_type="script",
        entity_id=entity_id,
        created_at=clock.utcnow(),
    )
    try:
        result = provider.generate_structured(request, ScriptDraft)
    except ProviderUnavailable as exc:
        run.error, run.latency_ms = str(exc), int((time.perf_counter() - started) * 1000)
        db.add(run)
        db.commit()
        raise Unavailable(
            f"{exc} You can switch to the offline demo provider in Settings.", code="ai_provider_unavailable"
        ) from exc
    except (OutputInvalid, ProviderError) as exc:
        run.error, run.latency_ms = str(exc), int((time.perf_counter() - started) * 1000)
        db.add(run)
        db.commit()
        raise Unavailable(str(exc), code="ai_generation_failed") from exc
    run.outcome, run.input_tokens, run.output_tokens = "ok", result.input_tokens, result.output_tokens
    run.latency_ms, run.attempts = result.latency_ms, result.attempts
    db.add(run)
    return result.data


def generate_script(db: Session, user: User, body: GenerateScriptIn) -> ContentScript:
    provider = get_provider(db)
    idea = get_idea(db, user, body.idea_id) if body.idea_id else None
    draft = _generate(
        db, user, provider, topic=body.topic, duration=body.duration_seconds, style=body.style, language=body.language
    )
    scenes = fit_durations([s.model_dump() for s in draft.body], body.duration_seconds)
    script = ContentScript(
        user_id=user.id,
        idea_id=idea.id if idea else None,
        title=draft.title,
        hook=draft.hook,
        body=scenes,
        call_to_action=draft.call_to_action,
        language=body.language,
        style=body.style,
        duration_seconds=sum(s["duration_seconds"] for s in scenes),
        provider=provider.name,
        model=provider.model,
        version=1,
        status=ScriptStatus.generated,
    )
    db.add(script)
    if idea:
        idea.status = IdeaStatus.scripted
    db.commit()
    return script


def get_script(db: Session, user: User, script_id: str) -> ContentScript:
    script = db.scalar(select(ContentScript).where(ContentScript.id == script_id, ContentScript.user_id == user.id))
    if script is None:
        raise NotFound("Script not found")
    return script


def update_script(db: Session, user: User, script_id: str, patch: ScriptPatch) -> ContentScript:
    script = get_script(db, user, script_id)
    data = patch.model_dump(exclude_none=True)
    if not data:
        raise ValidationFailed("Nothing to update")
    for key, value in data.items():
        setattr(script, key, value)
    script.duration_seconds = sum(s["duration_seconds"] for s in script.body)
    script.version += 1
    script.status = ScriptStatus.edited
    db.commit()
    return script


def regenerate_script(db: Session, user: User, script_id: str) -> ContentScript:
    script = get_script(db, user, script_id)
    provider = get_provider(db)
    draft = _generate(
        db,
        user,
        provider,
        topic=script.title,
        duration=script.duration_seconds or 30,
        style=script.style,
        language=script.language,
        variation=script.version,
        entity_id=script.id,
    )
    scenes = fit_durations([s.model_dump() for s in draft.body], script.duration_seconds or 30)
    script.hook, script.body, script.call_to_action = draft.hook, scenes, draft.call_to_action
    script.duration_seconds = sum(s["duration_seconds"] for s in scenes)
    script.provider, script.model = provider.name, provider.model
    script.version += 1
    script.status = ScriptStatus.generated
    audit(db, "script.regenerated", user_id=user.id, entity_type="script", entity_id=script.id)
    db.commit()
    return script
