from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app import clock
from app.db.models import AuditLog, RefreshToken
from tests.conftest import EMAIL, PASSWORD

LOGIN = "/api/v1/auth/login"


def test_login_sets_cookies_and_returns_user(client: TestClient, user) -> None:
    r = client.post(LOGIN, json={"email": EMAIL, "password": PASSWORD})
    assert r.status_code == 200
    assert r.json()["user"]["email"] == EMAIL
    assert "password" not in r.text
    set_cookie = " ".join(r.headers.get_list("set-cookie")).lower()
    assert "cp_access=" in set_cookie and "httponly" in set_cookie
    assert client.cookies.get("cp_session") == "1"
    assert client.cookies.get("cp_csrf")


def test_wrong_password_and_unknown_email_look_the_same(client: TestClient, user) -> None:
    a = client.post(LOGIN, json={"email": EMAIL, "password": "wrong-password"})
    b = client.post(LOGIN, json={"email": "nobody@example.com", "password": "wrong-password"})
    assert a.status_code == b.status_code == 401
    assert a.json()["detail"] == b.json()["detail"]
    assert a.json()["code"] == "invalid_credentials"


def test_login_is_throttled_after_repeated_failures(client: TestClient, user) -> None:
    for _ in range(5):
        client.post(LOGIN, json={"email": EMAIL, "password": "bad"})
    r = client.post(LOGIN, json={"email": EMAIL, "password": PASSWORD})
    assert r.status_code == 429
    assert "retry-after" in r.headers


def test_me_requires_a_session(client: TestClient) -> None:
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.headers["content-type"].startswith("application/problem+json")


def test_me_with_session_and_bearer(authed: TestClient) -> None:
    assert authed.get("/api/v1/auth/me").json()["email"] == EMAIL


def test_state_changing_requests_need_csrf_when_using_cookies(authed: TestClient) -> None:
    del authed.headers["X-CSRF-Token"]
    r = authed.put("/api/v1/settings", json={"publishing_paused": False})
    assert r.status_code == 403 and r.json()["code"] == "csrf_failed"


def test_foreign_origin_is_rejected(authed: TestClient) -> None:
    authed.headers["Origin"] = "https://evil.example"
    r = authed.put("/api/v1/settings", json={"publishing_paused": False})
    assert r.status_code == 403 and r.json()["code"] == "bad_origin"


def test_refresh_rotates_and_old_token_triggers_family_revocation(client: TestClient, user, db) -> None:
    client.post(LOGIN, json={"email": EMAIL, "password": PASSWORD})
    csrf = client.cookies.get("cp_csrf")
    old = client.cookies.get("cp_refresh", path="/api/v1/auth")
    r = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert r.status_code == 200
    new = client.cookies.get("cp_refresh", path="/api/v1/auth")
    assert new != old
    csrf = client.cookies.get("cp_csrf")  # rotated along with the session

    # An attacker replays the stolen old token.
    client.cookies.set("cp_refresh", old, path="/api/v1/auth")
    replay = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert replay.status_code == 401 and replay.json()["code"] == "token_reuse"

    # The legitimate (newer) token is now dead too.
    client.cookies.set("cp_refresh", new, path="/api/v1/auth")
    again = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert again.status_code == 401
    rows = db.scalars(select(RefreshToken)).all()
    assert all(r.revoked_at is not None for r in rows)
    assert db.scalar(select(AuditLog).where(AuditLog.action == "auth.refresh_reuse_detected"))


def test_expired_refresh_token_is_rejected(client: TestClient, user, db) -> None:
    client.post(LOGIN, json={"email": EMAIL, "password": PASSWORD})
    for row in db.scalars(select(RefreshToken)):
        row.expires_at = clock.utcnow() - timedelta(seconds=1)
    db.commit()
    r = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": client.cookies.get("cp_csrf")})
    assert r.status_code == 401


def test_logout_revokes_the_session(client: TestClient, user) -> None:
    client.post(LOGIN, json={"email": EMAIL, "password": PASSWORD})
    csrf = client.cookies.get("cp_csrf")
    refresh_token = client.cookies.get("cp_refresh", path="/api/v1/auth")
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    # Replay the old cookies as an attacker who copied them before logout would.
    client.cookies.set("cp_refresh", refresh_token, path="/api/v1/auth")
    client.cookies.set("cp_csrf", csrf)
    r = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert r.status_code == 401


def test_register_only_works_for_the_first_user(client: TestClient) -> None:
    ok = client.post("/api/v1/auth/register", json={"email": "first@example.com", "password": "a-long-password-1"})
    assert ok.status_code == 201
    again = client.post("/api/v1/auth/register", json={"email": "second@example.com", "password": "a-long-password-2"})
    assert again.status_code == 404


def test_weak_passwords_are_rejected_on_register(client: TestClient) -> None:
    r = client.post("/api/v1/auth/register", json={"email": "first@example.com", "password": "short"})
    assert r.status_code == 422 and r.json()["code"] == "validation_error"
