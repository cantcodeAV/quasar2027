.PHONY: up down migrate seed api web web-build test e2e lint
up:
	docker compose up -d --wait
down:
	docker compose down
migrate:
	cd apps/api && uv run alembic upgrade head
seed:
	cd apps/api && uv run python -m app.scripts.seed_demo
api:
	cd apps/api && uv run uvicorn app.main:app --port 8000
web-build:
	cd apps/web && npm ci && npm run build
web:
	cd apps/web && npm start
test:
	cd apps/api && uv run pytest -q
e2e:
	cd apps/web && npm run e2e
lint:
	cd apps/api && uv run ruff check . && uv run alembic check
	cd apps/web && npm run typecheck && npm run lint
