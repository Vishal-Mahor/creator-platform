from app.config import Settings
from app.main import create_app


def test_app_builds_and_exposes_openapi() -> None:
    app = create_app()
    schema = app.openapi()
    assert schema["info"]["title"] == "Creator Platform API"


def test_cloud_ai_is_off_by_default() -> None:
    assert Settings().cloud_ai_allowed is False


def test_publishing_is_paused_by_default() -> None:
    assert Settings().publishing_paused_default is True
