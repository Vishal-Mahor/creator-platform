from typing import Any

import httpx

from app.ai.provider import (
    AIProvider,
    GenerationRequest,
    ProviderError,
    ProviderUnavailable,
    RawCompletion,
)


class OllamaProvider(AIProvider):
    name = "ollama"
    local = True

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        num_ctx: int = 8192,
        timeout: float = 300.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.num_ctx = num_ctx
        self._client = httpx.Client(
            base_url=self.base_url, timeout=httpx.Timeout(timeout, connect=5.0), transport=transport
        )

    def _complete(self, request: GenerationRequest, json_schema: dict[str, Any] | None) -> RawCompletion:
        messages = ([{"role": "system", "content": request.system}] if request.system else []) + [
            {"role": "user", "content": request.prompt}
        ]
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,  # no reasoning text mixed into JSON answers
            "options": {"num_ctx": self.num_ctx, "temperature": request.temperature},
        }
        if json_schema is not None:
            body["format"] = json_schema  # Ollama constrains the output to this schema
        try:
            res = self._client.post("/api/chat", json=body)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise ProviderUnavailable(f"Ollama is not reachable at {self.base_url}. Is it running?") from exc
        except httpx.TimeoutException as exc:
            raise ProviderUnavailable("Ollama took too long to answer. The model may still be loading.") from exc
        if res.status_code == 404:
            raise ProviderUnavailable(f"Model '{self.model}' is not available. Run: ollama pull {self.model}")
        if res.status_code >= 400:
            raise ProviderError(f"Ollama returned {res.status_code}: {res.text[:200]}")
        data = res.json()
        return RawCompletion(
            data.get("message", {}).get("content", ""), data.get("prompt_eval_count"), data.get("eval_count")
        )

    def health(self) -> tuple[bool, str]:
        try:
            res = self._client.get("/api/tags", timeout=2.0)
            res.raise_for_status()
        except httpx.HTTPError:
            return False, f"Ollama is not reachable at {self.base_url}"
        names = {m.get("name", "") for m in res.json().get("models", [])}
        if not any(n == self.model or n.split(":")[0] == self.model for n in names):
            return False, f"Model '{self.model}' is not pulled"
        return True, "ok"
