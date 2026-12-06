.PHONY: help install hooks lint format typecheck test check up down logs migrate fe-install fe-dev fe-lint fe-typecheck fe-test fe-build fe-check check-all

BACKEND := apps/backend

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-12s %s\n", $$1, $$2}'

install: ## Install backend dependencies
	cd $(BACKEND) && uv sync

hooks: ## Install git pre-commit hooks
	cd $(BACKEND) && uv run pre-commit install --config ../../.pre-commit-config.yaml

lint: ## Lint and check formatting
	cd $(BACKEND) && uv run ruff check . && uv run ruff format --check .

format: ## Auto-format code
	cd $(BACKEND) && uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static type check
	cd $(BACKEND) && uv run mypy app

test: ## Run backend tests
	cd $(BACKEND) && uv run pytest

check: lint typecheck test ## Everything CI runs for the backend

up: ## Start all services (available after CP-018)
	docker compose up --build -d

down: ## Stop all services
	docker compose down

logs: ## Follow service logs
	docker compose logs -f

migrate: ## Apply database migrations (available after CP-020)
	docker compose run --rm migrate

fe-install: ## Install frontend dependencies
	pnpm install

fe-dev: ## Run the UI on http://localhost:3000 (mock data by default)
	pnpm --filter creator-frontend dev

fe-lint: ## Lint the frontend
	pnpm --filter creator-frontend lint

fe-typecheck: ## Type check the frontend
	pnpm --filter creator-frontend typecheck

fe-test: ## Run frontend tests
	pnpm --filter creator-frontend test

fe-build: ## Production build of the frontend
	pnpm --filter creator-frontend build

fe-check: fe-lint fe-typecheck fe-test ## Everything CI runs for the frontend

check-all: check fe-check ## Backend and frontend checks
