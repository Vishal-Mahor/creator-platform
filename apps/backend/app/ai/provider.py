import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError


class ProviderError(Exception):
    """The provider answered, but not usefully."""


class ProviderUnavailable(ProviderError):
    """The provider could not be reached or the model is missing."""


class OutputInvalid(ProviderError):
    """The model kept returning output that does not match the required schema."""


@dataclass
class GenerationRequest:
    prompt: str
    system: str | None = None
    task: str = "generate"
    temperature: float = 0.7
    context: dict[str, Any] = field(default_factory=dict)  # structured inputs; only the offline provider reads them


@dataclass
class RawCompletion:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass
class StructuredResult[T: BaseModel]:
    data: T
    provider: str
    model: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    attempts: int


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)


def extract_json(text: str) -> Any:
    """Models sometimes wrap JSON in code fences or reasoning tags. Strip those, then parse."""
    cleaned = _FENCE.sub("", _THINK.sub("", text)).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


class AIProvider(ABC):
    name: str
    model: str
    local: bool = True
    max_repairs = 2

    @abstractmethod
    def _complete(self, request: GenerationRequest, json_schema: dict[str, Any] | None) -> RawCompletion: ...

    @abstractmethod
    def health(self) -> tuple[bool, str]: ...

    def generate_structured[T: BaseModel](self, request: GenerationRequest, schema: type[T]) -> StructuredResult[T]:
        """Ask for JSON, validate it with Pydantic, and feed validation errors back for a repair try."""
        started = time.perf_counter()
        json_schema = schema.model_json_schema()
        prompt = request.prompt
        tokens_in = tokens_out = 0
        last_error = ""
        for attempt in range(1, self.max_repairs + 2):
            raw = self._complete(
                GenerationRequest(prompt, request.system, request.task, request.temperature, request.context),
                json_schema,
            )
            tokens_in += raw.input_tokens or 0
            tokens_out += raw.output_tokens or 0
            try:
                data = schema.model_validate(extract_json(raw.text))
            except (ValueError, ValidationError) as exc:
                last_error = str(exc)[:600]
                prompt = (
                    f"{request.prompt}\n\nYour previous answer was not valid ({last_error}). "
                    "Reply again with only the corrected JSON object."
                )
                continue
            return StructuredResult(
                data,
                self.name,
                self.model,
                tokens_in or None,
                tokens_out or None,
                int((time.perf_counter() - started) * 1000),
                attempt,
            )
        raise OutputInvalid(f"{self.name} did not return valid output after {self.max_repairs + 1} tries: {last_error}")
