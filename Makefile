.PHONY: setup backend frontend check test

setup:
	cd backend && uv sync --locked
	cd frontend && pnpm install --frozen-lockfile

backend:
	cd backend && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend:
	cd frontend && pnpm dev

check:
	cd backend && uv run ruff format --check app tests
	cd backend && uv run ruff check app tests
	cd backend && uv run mypy app
	cd frontend && pnpm lint
	cd frontend && pnpm typecheck

test:
	cd backend && uv run pytest
	cd frontend && pnpm test -- --run

