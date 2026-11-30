#!/usr/bin/env bash
# End-to-end test: moto (fake S3) + FastAPI + production React build + Playwright.
# Requires: backend venv/deps incl. moto[server], frontend npm deps, Playwright Chromium.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${PYTHON:-python}"
WORK="$(mktemp -d)"
PIDS=()
cleanup() { for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null || true; done; rm -rf "$WORK"; }
trap cleanup EXIT

wait_for() {  # url, name
  for _ in $(seq 1 60); do curl -sf "$1" >/dev/null && return 0; sleep 0.5; done
  echo "$2 did not start; server logs:" >&2
  tail -n 30 "$WORK"/*.log >&2 || true
  exit 1
}

for port in 5001 8000 5173; do
  if curl -s -o /dev/null "http://127.0.0.1:$port"; then
    echo "Port $port is already in use; stop that server first." >&2; exit 1
  fi
done

export AWS_ACCESS_KEY_ID=testing AWS_SECRET_ACCESS_KEY=testing AWS_DEFAULT_REGION=us-east-1
export AWS_ENDPOINT_URL_S3=http://127.0.0.1:5001   # boto3 sends S3 calls to moto

"$PYTHON" -m moto.server -p 5001 >"$WORK/moto.log" 2>&1 & PIDS+=($!)
wait_for http://127.0.0.1:5001/moto-api/ "moto"
"$PYTHON" -c "import boto3; boto3.client('s3').create_bucket(Bucket='e2e-bucket')"

# `exec` makes each background PID the server itself, so cleanup really stops it.
(cd "$ROOT/backend" && S3_BUCKET=e2e-bucket DATABASE_PATH="$WORK/e2e.db" \
  exec "$PYTHON" -m uvicorn app.main:create_app --factory --port 8000 >"$WORK/api.log" 2>&1) & PIDS+=($!)
wait_for http://127.0.0.1:8000/api/v1/health "backend"

(cd "$ROOT/frontend" && VITE_API_BASE_URL=http://localhost:8000/api/v1 npm run build >/dev/null)
(cd "$ROOT/frontend" && exec node_modules/.bin/vite preview --port 5173 --strictPort \
  >"$WORK/web.log" 2>&1) & PIDS+=($!)
# vite binds "localhost", which may be ::1 (IPv6) on CI runners; curl tries both families.
wait_for http://localhost:5173 "frontend"

cd "$ROOT/frontend" && npx playwright test "$@"
