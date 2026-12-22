#!/usr/bin/env bash
# Runs every time the codespace starts. Safe to run again by hand.
set -euo pipefail
cd "$(dirname "$0")/.."
up() { curl -s -o /dev/null --max-time 2 "$1"; }
docker compose up -d --wait
if ! up http://127.0.0.1:8000/health; then
  (cd apps/api && exec setsid nohup uv run uvicorn app.main:app --port 8000) > /tmp/veriplace-api.log 2>&1 < /dev/null &
fi
if ! up http://127.0.0.1:3000; then
  (cd apps/web && exec setsid nohup npm start) > /tmp/veriplace-web.log 2>&1 < /dev/null &
fi
for _ in $(seq 60); do
  if up http://127.0.0.1:8000/health && up http://127.0.0.1:3000; then
    echo "VeriPlace is running. Open port 3000 from the Ports tab."
    exit 0
  fi
  sleep 1
done
echo "VeriPlace did not start. See /tmp/veriplace-api.log and /tmp/veriplace-web.log" >&2
exit 1
