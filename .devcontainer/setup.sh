#!/usr/bin/env bash
# Runs once, when the codespace is created.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -f .env ]; then
  sed "s/^JWT_SECRET=.*/JWT_SECRET=$(openssl rand -hex 32)/" .env.example > .env
fi
docker compose up -d --wait
docker pull -q python:3.12-alpine
docker pull -q node:22-alpine
(cd apps/api && uv sync && uv run alembic upgrade head && uv run python -m app.scripts.seed_demo)
(cd apps/web && npm ci --no-fund --no-audit && npm run build)
