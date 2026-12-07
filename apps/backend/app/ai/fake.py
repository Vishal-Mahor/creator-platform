import json
from typing import Any

from app.ai.provider import AIProvider, GenerationRequest, OutputInvalid, RawCompletion


class FakeProvider(AIProvider):
    """Offline demo provider: deterministic template text, no model and no network.

    It exists so the whole app can be tried without a GPU. The text is generic filler,
    not real research, so it is hidden in production builds.
    """

    name = "fake"
    model = "demo"
    local = True

    def _complete(self, request: GenerationRequest, json_schema: dict[str, Any] | None) -> RawCompletion:
        if request.task != "script":
            raise OutputInvalid("The offline provider only supports script generation")
        topic = str(request.context.get("topic", "this topic"))
        total = int(request.context.get("duration_seconds", 30))
        variation = int(request.context.get("variation", 0))
        shares = [0.15, 0.35, 0.3, 0.2]
        texts = [
            f"Here is the core idea behind {topic}.",
            f"{topic} works by doing one small thing well, then composing it with others.",
            "Example: a request comes in, one clear rule is applied, and the result is reused next time.",
            "Remember: keep it simple, measure it, and only then optimise.",
        ]
        if variation % 2:
            texts[1] = f"Think of {topic} as a pipeline: input, one clear rule, a predictable output."
        body = [{"text": t, "duration_seconds": max(3, round(total * s))} for t, s in zip(texts, shares, strict=True)]
        payload = {
            "title": topic[:300],
            "hook": f"Why does {topic.lower()} trip up so many developers?",
            "body": body,
            "call_to_action": "Follow for more engineering concepts.",
        }
        return RawCompletion(json.dumps(payload), input_tokens=0, output_tokens=0)

    def health(self) -> tuple[bool, str]:
        return True, "offline demo provider"
