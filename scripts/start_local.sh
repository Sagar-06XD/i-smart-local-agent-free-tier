#!/usr/bin/env bash
# AI SMART LOCAL AGENT — local server starter that does not depend on OpenCode.
# Starts the FastAPI backend (port 8000) and a static frontend server (port 8080).
# This script NEVER opens a browser. Press Ctrl-C to stop anything it started.
# Servers already running on those ports are left untouched.
set -euo pipefail

if [[ $# -gt 0 ]]; then
  echo "This server starter takes no arguments and never opens a browser." >&2
  echo "To open the site explicitly, use: ./start_website.command open" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export APP_ENV="${APP_ENV:-development}"
# The starter performs the one-off migration step itself, then starts uvicorn.
export RUN_DB_MIGRATIONS_ON_STARTUP=false
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
PY="$BACKEND/.venv/bin/python"
BACKEND_HEALTH="http://127.0.0.1:8000/api/health"
FRONTEND_URL="http://127.0.0.1:8080/index.html"
PIDS=()

cleanup() {
  for pid in "${PIDS[@]:-}"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
    fi
  done
}
trap cleanup EXIT INT TERM

if [[ ! -x "$PY" ]]; then
  echo "Backend virtual environment not found at $PY"
  echo "Create it first: cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
  exit 1
fi

if ! curl -sf "$BACKEND_HEALTH" >/dev/null 2>&1; then
  echo "Preparing local schema (one-off migration step) ..."
  if ! (cd "$BACKEND" && "$PY" -m app.scripts.migrate_db); then
    echo "Local schema migration step failed; backend was not started." >&2
    exit 1
  fi
  echo "Starting backend on http://127.0.0.1:8000 ..."
  (cd "$BACKEND" && "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000) &
  PIDS+=("$!")
fi

if ! curl -sf "$FRONTEND_URL" >/dev/null 2>&1; then
  echo "Starting frontend on http://127.0.0.1:8080 ..."
  python3 -m http.server 8080 --directory "$FRONTEND" >/dev/null 2>&1 &
  PIDS+=("$!")
fi

for _ in $(seq 1 20); do
  if curl -sf "$BACKEND_HEALTH" >/dev/null 2>&1 && curl -sf "$FRONTEND_URL" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

if ! curl -sf "$BACKEND_HEALTH" >/dev/null 2>&1 || ! curl -sf "$FRONTEND_URL" >/dev/null 2>&1; then
  echo "Startup check failed. Inspect backend.log or run the commands manually (see README)."
  exit 1
fi

echo "Frontend: $FRONTEND_URL"
echo "Backend:  $BACKEND_HEALTH"
echo "API docs: http://127.0.0.1:8000/docs"
echo "No browser was opened. Use './start_website.command open' if you want to view the site."

if [[ ${#PIDS[@]} -gt 0 ]]; then
  echo "Press Ctrl-C to stop the servers started by this script."
  wait
else
  echo "Both servers were already running."
fi
