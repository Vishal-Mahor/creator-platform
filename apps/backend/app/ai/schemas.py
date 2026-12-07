from pydantic import BaseModel, Field


class DraftScene(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    duration_seconds: int = Field(ge=1, le=60)


class ScriptDraft(BaseModel):
    """What the model must return for a short-video script."""

    title: str = Field(min_length=1, max_length=300)
    hook: str = Field(min_length=1, max_length=600)
    body: list[DraftScene] = Field(min_length=2, max_length=12)
    call_to_action: str = Field(min_length=1, max_length=600)
