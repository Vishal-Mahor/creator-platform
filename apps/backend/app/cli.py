"""Command line tools.   python -m app.cli --help"""

import argparse
import getpass
import sys
from pathlib import Path

from sqlalchemy import select

from app.db.base import get_session_factory
from app.db.models import TrendIdea, User
from app.errors import AppError
from app.security import crypto
from app.services import auth as auth_svc


def cmd_migrate(_: argparse.Namespace) -> int:
    from alembic import command
    from alembic.config import Config

    root = Path(__file__).resolve().parents[1]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    command.upgrade(cfg, "head")
    print("Database is up to date.")
    return 0


def cmd_create_user(args: argparse.Namespace) -> int:
    password = args.password or getpass.getpass("Password (12+ characters): ")
    if len(password) < 12:
        print("Password must be at least 12 characters.", file=sys.stderr)
        return 1
    with get_session_factory()() as db:
        try:
            user = auth_svc.create_user(db, args.email, password)
            db.commit()
        except AppError as exc:
            print(exc.detail, file=sys.stderr)
            return 1
    print(f"Created user {user.email}")
    return 0


def cmd_seed_demo(args: argparse.Namespace) -> int:
    """Sample ideas so Discover is not empty on first run. Safe to run twice."""
    samples = [
        ("How Redis caching actually works", "Cache-aside, TTLs and eviction in 30 seconds.", 0.92, 0.81),
        ("Why idempotency keys prevent double charges", "Retries and duplicate requests, explained.", 0.88, 0.74),
        ("SQLite as a job queue", "Atomic claims without a separate broker.", 0.85, 0.69),
        ("What a Docker layer really is", "Layers, caching and Dockerfile order.", 0.8, 0.77),
    ]
    with get_session_factory()() as db:
        user = db.scalar(select(User).where(User.email == auth_svc.normalize_email(args.email)))
        if user is None:
            print("No such user. Create it first with: python -m app.cli create-user EMAIL", file=sys.stderr)
            return 1
        added = 0
        for title, desc, rel, perf in samples:
            if db.scalar(select(TrendIdea.id).where(TrendIdea.user_id == user.id, TrendIdea.title == title)):
                continue
            db.add(
                TrendIdea(
                    user_id=user.id,
                    title=title,
                    description=desc,
                    source_type="manual",
                    relevance_score=rel,
                    performance_score=perf,
                )
            )
            added += 1
        db.commit()
    print(f"Added {added} sample ideas.")
    return 0


def cmd_generate_key(_: argparse.Namespace) -> int:
    print(f"TOKEN_ENCRYPTION_KEYS=k1:{crypto.generate_key()}")
    return 0


def cmd_generate_secret(_: argparse.Namespace) -> int:
    import secrets

    print(f"JWT_SECRET={secrets.token_urlsafe(48)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("migrate", help="Create or update the database tables").set_defaults(func=cmd_migrate)
    p = sub.add_parser("create-user", help="Create the owner account")
    p.add_argument("email")
    p.add_argument("--password", help="Prefer the prompt; passwords on the command line end up in shell history")
    p.set_defaults(func=cmd_create_user)
    p = sub.add_parser("seed-demo", help="Add a few sample ideas")
    p.add_argument("email")
    p.set_defaults(func=cmd_seed_demo)
    sub.add_parser("generate-key", help="Print a new token encryption key").set_defaults(func=cmd_generate_key)
    sub.add_parser("generate-secret", help="Print a new JWT secret").set_defaults(func=cmd_generate_secret)
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
