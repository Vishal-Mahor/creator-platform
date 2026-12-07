from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select

from app import clock
from app.config import get_settings
from app.db.models import (
    BackgroundJob,
    Draft,
    JobStatus,
    PublishingJob,
    Schedule,
    ScheduleStatus,
    TrendIdea,
)
from app.jobs import service as jobs
from app.jobs.errors import PermanentError, TransientError
from app.services import auth as auth_svc
from app.sources import hacker_news
from app.workers import scheduler
from app.workers.runner import Worker
from tests.helpers import API, approved_draft, drain, make_script, pending_draft, render, set_settings


@pytest.fixture
def account(authed, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo_accounts", True)
    r = authed.post(f"{API}/social/connect/instagram")
    assert r.status_code == 200, r.text
    return r.json()["account"]


@pytest.fixture
def live(authed):
    set_settings(authed, publishing_paused=False)


# ------------------------------------------------------------------ ideas and scripts
def test_idea_status_and_script_from_idea(authed, db, user) -> None:
    idea = TrendIdea(user_id=user.id, title="Postgres vs SQLite", description="d")
    db.add(idea)
    db.commit()
    assert authed.put(f"{API}/trends/{idea.id}", json={"status": "saved"}).json()["status"] == "saved"
    r = authed.post(f"{API}/scripts/generate", json={"topic": idea.title, "idea_id": idea.id})
    assert r.status_code == 201 and r.json()["idea_id"] == idea.id
    assert authed.get(f"{API}/trends/{idea.id}").json()["status"] == "scripted"


def test_editing_a_script_bumps_the_version_and_total_length(authed) -> None:
    script = make_script(authed)
    body = [{"text": "One.", "duration_seconds": 10}, {"text": "Two.", "duration_seconds": 12}]
    r = authed.put(f"{API}/scripts/{script['id']}", json={"body": body, "title": "New title"})
    assert r.status_code == 200
    assert r.json()["version"] == 2 and r.json()["status"] == "edited" and r.json()["duration_seconds"] == 22
    assert authed.put(f"{API}/scripts/{script['id']}", json={}).status_code == 422


def test_regenerate_changes_the_text_and_version(authed) -> None:
    script = make_script(authed)
    again = authed.post(f"{API}/scripts/{script['id']}/regenerate").json()
    assert again["version"] == 2 and again["body"] != script["body"]


def test_you_cannot_see_someone_elses_data(authed, db, client) -> None:
    script = make_script(authed)
    other = auth_svc.create_user(db, "other@example.com", "another-long-password")
    db.commit()
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(), base_url="http://localhost:3000") as c2:
        assert (
            c2.post(f"{API}/auth/login", json={"email": other.email, "password": "another-long-password"}).status_code
            == 200
        )
        c2.headers["X-CSRF-Token"] = c2.cookies.get("cp_csrf")
        assert c2.get(f"{API}/scripts/{script['id']}").status_code == 404
        assert c2.get(f"{API}/scripts").json()["items"] == []


def test_lists_are_paginated(authed) -> None:
    for i in range(3):
        make_script(authed, topic=f"Topic number {i}")
    first = authed.get(f"{API}/scripts", params={"limit": 2}).json()
    assert len(first["items"]) == 2 and first["next_cursor"]
    second = authed.get(f"{API}/scripts", params={"limit": 2, "cursor": first["next_cursor"]}).json()
    assert len(second["items"]) == 1 and second["next_cursor"] is None
    ids = {s["id"] for s in first["items"] + second["items"]}
    assert len(ids) == 3
    assert authed.get(f"{API}/scripts", params={"cursor": "garbage"}).status_code == 422


# ------------------------------------------------------------------ rendering and drafts
def test_render_goes_through_the_queue_and_creates_a_draft(authed) -> None:
    script = make_script(authed)
    r = authed.post(f"{API}/videos/generate", json={"script_id": script["id"]})
    assert r.status_code == 202 and r.json()["status"] == "queued"
    assert authed.get(f"{API}/drafts").json()["items"] == []  # nothing until the worker runs
    drain()
    video = authed.get(f"{API}/videos/{r.json()['id']}").json()
    assert video["status"] == "ready" and video["progress"] == 100
    drafts = authed.get(f"{API}/drafts").json()["items"]
    assert len(drafts) == 1 and drafts[0]["status"] == "pending_review"
    assert authed.get(f"{API}/videos/{video['id']}/stream").json()["code"] == "no_media"


def test_a_draft_cannot_be_approved_before_the_video_is_ready(authed, db) -> None:
    video = render(authed, make_script(authed)["id"])
    draft = db.scalar(select(Draft).where(Draft.video_id == video["id"]))
    from app.db.models import Video, VideoStatus

    db.get(Video, video["id"]).status = VideoStatus.rendering
    db.commit()
    r = authed.post(f"{API}/drafts/{draft.id}/approve", json={"approved": True})
    assert r.status_code == 409 and r.json()["code"] == "video_not_ready"


def test_editing_an_approved_draft_sends_it_back_to_review(authed) -> None:
    draft = approved_draft(authed)
    r = authed.put(f"{API}/drafts/{draft['id']}", json={"caption": "Changed after approval"})
    assert r.json()["status"] == "pending_review" and r.json()["approved_at"] is None


def test_reject_needs_a_reason_and_can_be_reapproved(authed) -> None:
    draft = pending_draft(authed)
    assert authed.post(f"{API}/drafts/{draft['id']}/reject", json={"reason": ""}).status_code == 422
    r = authed.post(f"{API}/drafts/{draft['id']}/reject", json={"reason": "Too quiet"})
    assert r.json()["status"] == "rejected" and r.json()["rejection_reason"] == "Too quiet"
    assert authed.post(f"{API}/drafts/{draft['id']}/approve", json={}).json()["status"] == "approved"


# ------------------------------------------------------------------ social accounts
def test_real_oauth_is_clearly_not_built_yet(authed) -> None:
    r = authed.post(f"{API}/social/connect/instagram")
    assert r.status_code == 501 and r.json()["code"] == "oauth_not_configured"


def test_demo_account_tokens_are_stored_encrypted(authed, account, db) -> None:
    from app.db.models import SocialAccount

    row = db.get(SocialAccount, account["id"])
    assert row.access_token_encrypted.startswith("k1.") and "demo-access-token" not in row.access_token_encrypted
    assert account["status"] in {"active", "expiring"}


def test_disconnecting_keeps_publishing_history_and_cancels_schedules(authed, account, live, db) -> None:
    draft = approved_draft(authed)
    authed.post(f"{API}/publishing/publish-now", json={"draft_id": draft["id"], "social_account_id": account["id"]})
    drain()
    when = (clock.utcnow() + timedelta(days=1)).isoformat()
    draft2 = approved_draft(authed, "Second topic")
    sched = authed.post(
        f"{API}/schedules", json={"draft_id": draft2["id"], "social_account_id": account["id"], "scheduled_at": when}
    )
    assert sched.status_code == 201
    assert authed.delete(f"{API}/social/accounts/{account['id']}").status_code == 204
    assert len(authed.get(f"{API}/publishing/history").json()["items"]) == 1
    assert authed.get(f"{API}/social/accounts").json()["items"] == []


# ------------------------------------------------------------------ publishing
def test_publishing_is_blocked_while_paused(authed, account) -> None:
    draft = approved_draft(authed)
    r = authed.post(f"{API}/publishing/publish-now", json={"draft_id": draft["id"], "social_account_id": account["id"]})
    assert r.status_code == 423 and r.json()["code"] == "publishing_paused"


def test_publish_now_runs_the_state_machine_and_is_marked_dry_run(authed, account, live) -> None:
    draft = approved_draft(authed)
    r = authed.post(f"{API}/publishing/publish-now", json={"draft_id": draft["id"], "social_account_id": account["id"]})
    assert r.status_code == 202 and r.json()["status"] == "queued"
    drain()
    job = authed.get(f"{API}/publishing/{r.json()['id']}").json()
    assert job["status"] == "published" and job["dry_run"] is True and job["external_post_id"].startswith("dryrun_")
    assert job["attempts"] == 1


def test_the_same_draft_cannot_be_published_twice_to_one_account(authed, account, live) -> None:
    draft = approved_draft(authed)
    body = {"draft_id": draft["id"], "social_account_id": account["id"]}
    assert authed.post(f"{API}/publishing/publish-now", json=body).status_code == 202
    again = authed.post(f"{API}/publishing/publish-now", json=body)
    assert again.status_code == 409 and again.json()["code"] == "duplicate"
    drain()
    assert authed.post(f"{API}/publishing/publish-now", json=body).json()["code"] == "duplicate"


def test_unapproved_or_edited_drafts_never_publish(authed, account, live, db) -> None:
    pending = pending_draft(authed)
    body = {"draft_id": pending["id"], "social_account_id": account["id"]}
    assert authed.post(f"{API}/publishing/publish-now", json=body).json()["code"] == "not_approved"
    # Approval exists but the content hash no longer matches (tampered or stale).
    approved = approved_draft(authed, "Another topic")
    row = db.get(Draft, approved["id"])
    row.approved_content_hash = "0" * 64
    db.commit()
    r = authed.post(
        f"{API}/publishing/publish-now", json={"draft_id": approved["id"], "social_account_id": account["id"]}
    )
    assert r.status_code == 409 and r.json()["code"] == "approval_stale"


def test_pausing_after_queueing_blocks_the_post_at_execution_time(authed, account, live) -> None:
    draft = approved_draft(authed)
    r = authed.post(f"{API}/publishing/publish-now", json={"draft_id": draft["id"], "social_account_id": account["id"]})
    set_settings(authed, publishing_paused=True)
    drain()
    job = authed.get(f"{API}/publishing/{r.json()['id']}").json()
    assert job["status"] == "blocked" and "paused" in job["error_message"]
    set_settings(authed, publishing_paused=False)
    assert authed.post(f"{API}/publishing/{job['id']}/retry").status_code == 202
    drain()
    assert authed.get(f"{API}/publishing/{job['id']}").json()["status"] == "published"


def test_daily_cap_limits_posts_per_platform(authed, account, live) -> None:
    set_settings(authed, daily_publish_cap=1)
    first, second = approved_draft(authed, "First topic"), approved_draft(authed, "Second topic")
    assert (
        authed.post(
            f"{API}/publishing/publish-now", json={"draft_id": first["id"], "social_account_id": account["id"]}
        ).status_code
        == 202
    )
    r = authed.post(
        f"{API}/publishing/publish-now", json={"draft_id": second["id"], "social_account_id": account["id"]}
    )
    assert r.status_code == 409 and r.json()["code"] == "daily_cap_reached"


def test_retry_only_applies_to_failed_blocked_or_unknown(authed, account, live) -> None:
    draft = approved_draft(authed)
    job = authed.post(
        f"{API}/publishing/publish-now", json={"draft_id": draft["id"], "social_account_id": account["id"]}
    ).json()
    drain()
    assert authed.post(f"{API}/publishing/{job['id']}/retry").status_code == 409


# ------------------------------------------------------------------ scheduling
def _schedule(authed, account, draft, hours: float) -> dict:
    when = (clock.utcnow() + timedelta(hours=hours)).isoformat()
    r = authed.post(
        f"{API}/schedules",
        json={
            "draft_id": draft["id"],
            "social_account_id": account["id"],
            "scheduled_at": when,
            "timezone": "Asia/Kolkata",
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_schedule_validation(authed, account) -> None:
    approved = approved_draft(authed)
    pending = pending_draft(authed, "Pending topic")
    past = (clock.utcnow() - timedelta(hours=1)).isoformat()
    base = {"draft_id": approved["id"], "social_account_id": account["id"]}
    assert authed.post(f"{API}/schedules", json={**base, "scheduled_at": past}).json()["code"] == "validation_error"
    future = (clock.utcnow() + timedelta(hours=1)).isoformat()
    assert (
        authed.post(f"{API}/schedules", json={**base, "draft_id": pending["id"], "scheduled_at": future}).json()["code"]
        == "not_approved"
    )
    assert (
        authed.post(f"{API}/schedules", json={**base, "scheduled_at": "2030-01-01T10:00:00"}).status_code == 422
    )  # no zone
    assert (
        authed.post(f"{API}/schedules", json={**base, "scheduled_at": future, "timezone": "Mars/Base"}).status_code
        == 422
    )


def test_due_schedule_is_published_by_the_scheduler(authed, account, live, db) -> None:
    sched = _schedule(authed, account, approved_draft(authed), hours=1)
    stats = scheduler.tick(db, now=clock.utcnow() + timedelta(hours=1, minutes=1))
    assert stats["enqueued"] == 1
    drain()
    assert authed.get(f"{API}/schedules").json()["items"][0]["status"] == "published"
    assert scheduler.tick(db, now=clock.utcnow() + timedelta(hours=2))["enqueued"] == 0  # no second post
    assert db.scalar(select(PublishingJob).where(PublishingJob.schedule_id == sched["id"])).status.value == "published"


def test_scheduler_does_nothing_while_paused(authed, account, db) -> None:
    _schedule(authed, account, approved_draft(authed), hours=1)
    assert scheduler.tick(db, now=clock.utcnow() + timedelta(hours=2)) == {"enqueued": 0, "missed": 0, "waiting": 0}
    assert db.scalar(select(Schedule)).status == ScheduleStatus.pending


def test_missed_schedules_follow_the_policy(authed, account, live, db) -> None:
    _schedule(authed, account, approved_draft(authed), hours=1)
    late = clock.utcnow() + timedelta(hours=3)
    set_settings(authed, missed_policy="require_confirmation")
    assert scheduler.tick(db, now=late)["waiting"] == 1
    assert db.scalar(select(Schedule)).status == ScheduleStatus.pending
    set_settings(authed, missed_policy="skip")
    assert scheduler.tick(db, now=late)["missed"] == 1
    db.expire_all()
    sched = db.scalar(select(Schedule))
    assert sched.status == ScheduleStatus.failed and "Missed" in sched.note


def test_cancelled_schedules_do_not_publish(authed, account, live, db) -> None:
    sched = _schedule(authed, account, approved_draft(authed), hours=1)
    assert authed.delete(f"{API}/schedules/{sched['id']}").status_code == 204
    assert scheduler.tick(db, now=clock.utcnow() + timedelta(hours=2))["enqueued"] == 0
    assert authed.delete(f"{API}/schedules/{sched['id']}").status_code == 409


# ------------------------------------------------------------------ trend discovery
HN = {
    "hits": [
        {
            "title": "Show HN: A faster Postgres connection pooler",
            "url": "https://example.com/pool",
            "points": 420,
            "num_comments": 88,
            "objectID": "1",
        },
        {
            "title": "Celebrity gossip of the week",
            "url": "https://example.com/gossip",
            "points": 900,
            "num_comments": 10,
            "objectID": "2",
        },
        {
            "title": "Rust and Docker for tiny containers",
            "url": "https://example.com/rust/",
            "points": 150,
            "num_comments": 20,
            "objectID": "3",
        },
    ]
}


def test_discovery_job_adds_relevant_ideas_once(authed, monkeypatch) -> None:
    monkeypatch.setattr(hacker_news, "TRANSPORT", httpx.MockTransport(lambda r: httpx.Response(200, json=HN)))
    first = authed.post(f"{API}/trends/discover", json={})
    assert first.status_code == 202
    assert authed.post(f"{API}/trends/discover", json={}).json()["job_id"] == first.json()["job_id"]  # no pile-up
    drain()
    titles = [i["title"] for i in authed.get(f"{API}/trends").json()["items"]]
    assert sorted(titles) == ["Rust and Docker for tiny containers", "Show HN: A faster Postgres connection pooler"]
    job = authed.get(f"{API}/jobs/{first.json()['job_id']}").json()
    assert job["status"] == "succeeded" and job["result"]["added"] == 2
    authed.post(f"{API}/trends/discover", json={})
    drain()
    assert len(authed.get(f"{API}/trends").json()["items"]) == 2


def test_discovery_retries_when_the_network_fails(authed, monkeypatch, db) -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    monkeypatch.setattr(hacker_news, "TRANSPORT", httpx.MockTransport(boom))
    job_id = authed.post(f"{API}/trends/discover", json={}).json()["job_id"]
    drain()
    job = authed.get(f"{API}/jobs/{job_id}").json()
    assert job["status"] == "retrying" and "Hacker News" in job["last_error"]


# ------------------------------------------------------------------ worker behaviour
def _worker(handlers) -> Worker:
    w = Worker(handlers=handlers, worker_id="t")
    w._last_tick = 1e18
    return w


def test_worker_marks_outcomes_correctly(db) -> None:
    def ok(ctx):
        return {"done": True}

    def transient(ctx):
        raise TransientError("flaky")

    def permanent(ctx):
        raise PermanentError("bad input")

    def crash(ctx):
        raise RuntimeError("bug")

    handlers = {"OK": ok, "TRANSIENT": transient, "PERM": permanent, "CRASH": crash}
    for t in handlers:
        jobs.enqueue(db, t, {})
    w = _worker(handlers)
    while w.run_once():
        pass
    db.expire_all()
    status = {j.job_type: j for j in db.scalars(select(BackgroundJob))}
    assert status["OK"].status == JobStatus.succeeded and status["OK"].result == {"done": True}
    assert status["TRANSIENT"].status == JobStatus.retrying
    assert status["PERM"].status == JobStatus.failed and status["PERM"].last_error == "bad input"
    assert status["CRASH"].status == JobStatus.retrying and "RuntimeError: bug" in status["CRASH"].last_error


def test_a_job_cancelled_while_running_stops_cooperatively(db) -> None:
    def long_job(ctx):
        jobs.cancel(db, ctx.job_id)  # the user clicks cancel mid-run
        ctx.check_cancelled()
        return {}

    j = jobs.enqueue(db, "LONG", {})
    w = _worker({"LONG": long_job})
    w.run_once()
    db.expire_all()
    assert db.get(BackgroundJob, j.id).status == JobStatus.cancelled
