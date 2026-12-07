import os
import tempfile
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

# Configure before the app modules read settings.
_TMP = tempfile.mkdtemp(prefix="creator-test-")
os.environ.update(
    {
        "APP_ENV": "test",
        "DATABASE_URL": f"sqlite+libsql:///{_TMP}/test.db",
        "STORAGE_ROOT": f"{_TMP}/storage",
        "AI_DEFAULT_PROVIDER": "fake",
        "TOKEN_ENCRYPTION_KEYS": "k1:" + "QUJDREVGR0hJSktMTU5PUFFSU1RVVldYWVowMTIzNDU=",
        "PLACEHOLDER_RENDER_SECONDS": "0",
    }
)

from app import config  # noqa: E402
from app.db import models  # noqa: E402,F401
from app.db.base import Base, get_engine, get_session_factory  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services import auth as auth_svc  # noqa: E402

EMAIL = "owner@example.com"
PASSWORD = "a-long-test-password"


@pytest.fixture(autouse=True)
def fresh_db() -> Iterator[None]:
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    auth_svc.reset_limiter()
    yield


@pytest.fixture
def db() -> Iterator[object]:
    with get_session_factory()() as session:
        yield session


@pytest.fixture
def user(db):  # type: ignore[no-untyped-def]
    u = auth_svc.create_user(db, EMAIL, PASSWORD)
    db.commit()
    return u


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(), base_url="http://localhost:3000") as c:
        yield c


@pytest.fixture
def authed(client: TestClient, user) -> TestClient:  # type: ignore[no-untyped-def]
    """A client signed in through the real login flow, sending the CSRF header on every request."""
    r = client.post("/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = client.cookies.get("cp_csrf")
    client.headers["Origin"] = "http://localhost:3000"
    return client


def settings() -> config.Settings:
    return config.get_settings()
