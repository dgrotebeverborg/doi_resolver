#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8011}"
FRONTEND_PORT="${FRONTEND_PORT:-4173}"
API_BASE_URL="http://127.0.0.1:${BACKEND_PORT}"

if ! command -v npm >/dev/null 2>&1; then
  echo "npm is required to run frontend dev server."
  exit 1
fi

if [[ -x "${ROOT_DIR}/.venv/bin/uvicorn" ]]; then
  UVICORN_BIN="${ROOT_DIR}/.venv/bin/uvicorn"
else
  UVICORN_BIN="uvicorn"
fi

cleanup() {
  jobs -pr | xargs -r kill
}
trap cleanup EXIT INT TERM

echo "Starting backend on ${API_BASE_URL}"
(
  cd "${ROOT_DIR}/backend"
  "${UVICORN_BIN}" app.main:app --host 127.0.0.1 --port "${BACKEND_PORT}"
) &

echo "Starting frontend on http://127.0.0.1:${FRONTEND_PORT}"
(
  cd "${ROOT_DIR}/frontend"
  VITE_API_BASE_URL="${API_BASE_URL}" npm run dev -- --host 127.0.0.1 --port "${FRONTEND_PORT}"
) &

wait
