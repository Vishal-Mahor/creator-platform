from alembic import context
from sqlalchemy import Engine

from app.db import models  # noqa: F401 - registers all tables on Base.metadata
from app.db.base import Base, get_engine

target_metadata = Base.metadata


def _run(connection) -> None:  # type: ignore[no-untyped-def]
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,  # SQLite cannot ALTER most things; batch mode rebuilds the table
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations(engine: Engine | None = None) -> None:
    engine = engine or get_engine()
    with engine.connect() as connection:
        _run(connection)


run_migrations()
