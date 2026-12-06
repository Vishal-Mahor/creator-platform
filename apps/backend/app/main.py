from fastapi import FastAPI

from app.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    return FastAPI(
        title="Creator Platform API",
        version="0.1.0",
        docs_url="/docs" if settings.app_env != "production" else None,
    )


app = create_app()
