# Personal AI Creator Platform

Local-first platform that researches topics, writes scripts, renders short vertical videos
and publishes them (after human approval) to Instagram Reels and YouTube Shorts.

Architecture and plan: see the Blueprint v1.1 doc and the delivery tracker spreadsheet.

## Requirements
- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Node 22 and pnpm 9
- Docker with Compose (from CP-018)
- Make

## Quick start
```bash
cp .env.example .env     # then fill in secrets
make install
make hooks
make check               # lint + types + tests
make help
```

## Run the UI now (no backend needed)
```bash
make fe-install
make fe-dev            # http://localhost:3000 , sign in with any email and password
```
The UI runs on built-in mock data (`NEXT_PUBLIC_USE_MOCKS=true`). Set it to `false` in
`apps/frontend/.env.local` to talk to the FastAPI backend once it exists.

## Layout
```text
apps/backend    FastAPI API and worker
apps/frontend   Next.js dashboard (App Router, Tailwind, TanStack Query)
docs/decisions  Architecture decision records
storage/        Local media (git-ignored)
```

## Safety defaults
- Publishing is paused by default.
- Cloud AI providers are disabled by default.
- Never commit `.env` or real credentials.
