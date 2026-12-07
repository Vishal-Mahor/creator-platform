import time

from fastapi.testclient import TestClient

from app.workers.runner import Worker

API = "/api/v1"


def drain(limit: int = 50) -> int:
    """Run the worker until the queue is empty. The scheduler is exercised separately."""
    worker = Worker(worker_id="test-worker")
    worker._last_tick = time.monotonic() + 1e9
    ran = 0
    while ran < limit and worker.run_once():
        ran += 1
    return ran


def make_script(c: TestClient, topic: str = "How Redis caching works", seconds: int = 30) -> dict:
    r = c.post(f"{API}/scripts/generate", json={"topic": topic, "duration_seconds": seconds})
    assert r.status_code == 201, r.text
    return r.json()


def render(c: TestClient, script_id: str) -> dict:
    r = c.post(f"{API}/videos/generate", json={"script_id": script_id})
    assert r.status_code == 202, r.text
    drain()
    return c.get(f"{API}/videos/{r.json()['id']}").json()


def pending_draft(c: TestClient, topic: str = "How Redis caching works") -> dict:
    video = render(c, make_script(c, topic)["id"])
    drafts = c.get(f"{API}/drafts").json()["items"]
    return next(d for d in drafts if d["video_id"] == video["id"])


def approved_draft(c: TestClient, topic: str = "How Redis caching works") -> dict:
    draft = pending_draft(c, topic)
    r = c.post(f"{API}/drafts/{draft['id']}/approve", json={"approved": True})
    assert r.status_code == 200, r.text
    return r.json()


def set_settings(c: TestClient, **patch: object) -> dict:
    r = c.put(f"{API}/settings", json=patch)
    assert r.status_code == 200, r.text
    return r.json()
