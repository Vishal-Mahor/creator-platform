# 0001 - Monorepo and tooling

Status: accepted (2026-12-06)

## Decision
- One repository, `apps/backend` (Python 3.12, managed by `uv`) and `apps/frontend` (Next.js, `pnpm`).
- `ruff` for lint and format, `mypy --strict` for types, `pytest` for tests.
- `pre-commit` runs ruff, mypy, gitleaks and basic file hygiene before every commit.
- GitHub Actions repeats the same checks, so a skipped hook cannot reach `main`.
- `make` is the single entry point (`make help`).

## Why
Same commands locally and in CI, fast installs, and secret scanning from the first commit
because the project will hold OAuth tokens and provider keys.

## Consequences
- Contributors need `uv`, `pnpm`, `make` and Docker.
- The migration check in CI is added with the Alembic baseline (CP-020).
