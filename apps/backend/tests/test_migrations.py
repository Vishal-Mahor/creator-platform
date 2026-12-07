import tempfile
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from app.db import models  # noqa: F401
from app.db.base import Base, make_db_engine


def _config() -> Config:
    cfg = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).parents[1] / "alembic"))
    return cfg


def test_migrations_match_models_and_roll_back(monkeypatch) -> None:
    tmp = tempfile.mkdtemp()
    url = f"sqlite+libsql:///{tmp}/mig.db"
    engine = make_db_engine(url)
    import app.db.base as base

    monkeypatch.setattr(base, "get_engine", lambda: engine)
    cfg = _config()
    command.upgrade(cfg, "head")
    tables = set(inspect(engine).get_table_names())
    assert {"users", "background_jobs", "publishing_jobs", "drafts", "alembic_version"} <= tables

    with engine.connect() as conn:
        diff = compare_metadata(
            MigrationContext.configure(conn, opts={"compare_type": True, "render_as_batch": True}), Base.metadata
        )
    assert diff == [], f"models and migration differ: {diff}"

    command.downgrade(cfg, "base")
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
