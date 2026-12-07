import httpx
from sqlalchemy import select

from app.ai import router as ai_router
from app.db.models import AiGenerationRun, AuditLog
from tests.conftest import EMAIL
from tests.helpers import API, make_script, set_settings


def test_health_endpoints_need_no_login(client) -> None:
    assert client.get(f"{API}/health/live").json() == {"status": "ok"}
    r = client.get(f"{API}/health/ready")
    assert r.status_code == 200
    assert r.json()["checks"]["database"]["ok"] and r.json()["checks"]["storage"]["ok"]


def test_errors_are_problem_json_with_a_request_id(authed) -> None:
    r = authed.get(f"{API}/nope", headers={"X-Request-ID": "abc123"})
    assert r.status_code == 404
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["request_id"] == "abc123" and r.headers["x-request-id"] == "abc123"
    bad = authed.post(f"{API}/scripts/generate", json={"topic": "x"})
    assert bad.status_code == 422 and bad.json()["errors"][0]["field"] == "topic"


def test_every_data_endpoint_requires_login(client) -> None:
    for path in (
        "settings",
        "trends",
        "scripts",
        "videos",
        "drafts",
        "social/accounts",
        "schedules",
        "publishing/history",
        "jobs",
    ):
        assert client.get(f"{API}/{path}").status_code == 401, path


def test_settings_defaults_are_safe_and_changes_are_audited(authed, db) -> None:
    s = authed.get(f"{API}/settings").json()
    assert s["publishing_paused"] is True and s["cloud_ai_allowed"] is False
    set_settings(authed, publishing_paused=False)
    set_settings(authed, publishing_paused=True)
    actions = [a.action for a in db.scalars(select(AuditLog))]
    assert "publishing.resumed" in actions and "publishing.paused" in actions


def test_settings_validation(authed) -> None:
    assert authed.put(f"{API}/settings", json={"missed_policy": "whenever"}).status_code == 422
    assert authed.put(f"{API}/settings", json={"default_provider": "nope"}).status_code == 422
    # A cloud provider cannot be the default while cloud AI is off.
    providers = authed.get(f"{API}/settings").json()["providers"]
    for p in providers:
        if p["id"] == "openai":
            p["enabled"] = True
    set_settings(authed, providers=providers)
    stored = authed.get(f"{API}/settings").json()
    assert not next(p for p in stored["providers"] if p["id"] == "openai")["enabled"]


def test_turning_cloud_ai_off_disables_cloud_providers(authed) -> None:
    set_settings(authed, cloud_ai_allowed=True)
    providers = authed.get(f"{API}/settings").json()["providers"]
    for p in providers:
        if p["id"] == "openai":
            p["enabled"] = True
    set_settings(authed, providers=providers)
    assert next(p for p in authed.get(f"{API}/settings").json()["providers"] if p["id"] == "openai")["enabled"]
    set_settings(authed, cloud_ai_allowed=False)
    assert not next(p for p in authed.get(f"{API}/settings").json()["providers"] if p["id"] == "openai")["enabled"]


def test_enabled_cloud_provider_without_an_adapter_says_so(authed) -> None:
    set_settings(authed, cloud_ai_allowed=True)
    providers = authed.get(f"{API}/settings").json()["providers"]
    for p in providers:
        if p["id"] == "openai":
            p["enabled"] = True
    set_settings(authed, providers=providers, default_provider="openai")
    r = authed.post(f"{API}/scripts/generate", json={"topic": "Redis caching"})
    assert r.status_code == 501 and r.json()["code"] == "provider_not_implemented"


def _use_ollama(authed, monkeypatch, handler) -> None:
    monkeypatch.setattr(ai_router, "OLLAMA_TRANSPORT", httpx.MockTransport(handler))
    set_settings(authed, default_provider="ollama")


GOOD = (
    '{"title":"Redis in 30s","hook":"Why is Redis fast?","body":[{"text":"It keeps data in memory.","duration_seconds":15},'
    '{"text":"So reads skip the disk.","duration_seconds":15}],"call_to_action":"Follow for more."}'
)


def test_ollama_provider_returns_a_saved_script(authed, monkeypatch, db) -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = request.read().decode()
        return httpx.Response(200, json={"message": {"content": GOOD}, "prompt_eval_count": 120, "eval_count": 80})

    _use_ollama(authed, monkeypatch, handler)
    script = make_script(authed)
    assert script["provider"] == "ollama" and script["title"] == "Redis in 30s"
    assert '"format"' in seen["body"] and '"think":false' in seen["body"].replace(" ", "")
    run = db.scalar(select(AiGenerationRun))
    assert run.outcome == "ok" and run.input_tokens == 120 and run.output_tokens == 80


def test_invalid_model_output_is_repaired_with_feedback(authed, monkeypatch) -> None:
    replies = iter(["not json at all", '{"title": "x"}', GOOD])
    prompts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        prompts.append(request.read().decode())
        return httpx.Response(200, json={"message": {"content": next(replies)}})

    _use_ollama(authed, monkeypatch, handler)
    assert make_script(authed)["title"] == "Redis in 30s"
    assert len(prompts) == 3 and "previous answer was not valid" in prompts[1]


def test_model_that_never_returns_valid_output_gives_a_clear_error(authed, monkeypatch, db) -> None:
    _use_ollama(authed, monkeypatch, lambda r: httpx.Response(200, json={"message": {"content": "nope"}}))
    r = authed.post(f"{API}/scripts/generate", json={"topic": "Redis caching"})
    assert r.status_code == 503 and r.json()["code"] == "ai_generation_failed"
    assert db.scalar(select(AiGenerationRun)).outcome == "error"


def test_ollama_down_points_to_the_offline_provider(authed, monkeypatch) -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    _use_ollama(authed, monkeypatch, down)
    r = authed.post(f"{API}/scripts/generate", json={"topic": "Redis caching"})
    assert r.status_code == 503 and r.json()["code"] == "ai_provider_unavailable"
    assert "not reachable" in r.json()["detail"] and "offline demo" in r.json()["detail"]


def test_missing_model_tells_you_how_to_pull_it(authed, monkeypatch) -> None:
    _use_ollama(authed, monkeypatch, lambda r: httpx.Response(404, json={"error": "model not found"}))
    r = authed.post(f"{API}/scripts/generate", json={"topic": "Redis caching"})
    assert "ollama pull" in r.json()["detail"]


def test_scene_times_are_rescaled_when_the_model_miscounts(authed, monkeypatch) -> None:
    long = GOOD.replace('"duration_seconds":15', '"duration_seconds":40')
    _use_ollama(authed, monkeypatch, lambda r: httpx.Response(200, json={"message": {"content": long}}))
    script = make_script(authed, seconds=30)
    assert 27 <= script["duration_seconds"] <= 33


def test_login_email_is_case_insensitive(client, user) -> None:
    r = client.post(f"{API}/auth/login", json={"email": EMAIL.upper(), "password": "a-long-test-password"})
    assert r.status_code == 200
