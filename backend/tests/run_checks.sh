#!/usr/bin/env bash
# AI SMART LOCAL AGENT — local verification runner
# Usage:
#   bash backend/tests/run_checks.sh            # static checks only
#   bash backend/tests/run_checks.sh --server   # also boot FastAPI and run API smoke tests
#   bash backend/tests/run_checks.sh --fallback # isolated AI fallback / security tests
#   PYTHON_BIN=/path/to/python bash backend/tests/run_checks.sh --fallback
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$(cd "$HERE/.." && pwd)"
ROOT="$(cd "$BACKEND/.." && pwd)"
PY="${PYTHON_BIN:-$BACKEND/.venv/bin/python}"
SERVER_PID=""

cleanup() {
  if [[ -n "$SERVER_PID" ]] && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

echo "== Python syntax =="
"$PY" -m compileall -q "$BACKEND/app" "$BACKEND/tests"

echo "== Staging configuration static checks =="
"$PY" "$BACKEND/tests/test_staging_configuration.py"

echo "== Phase 1.1 static/mocked checks =="
"$PY" "$BACKEND/tests/test_phase1_1_fixes.py"

echo "== Frontend static validation =="
"$PY" "$BACKEND/tests/validate_frontend.py"

echo "== Secret scan =="
"$PY" "$BACKEND/tests/check_secrets.py"

echo "== Rate-limit strategy checks =="
(cd "$BACKEND" && "$PY" tests/test_rate_limit_strategy.py)

echo "== Database helper checks =="
(cd "$BACKEND" && "$PY" tests/test_db_helpers.py)

echo "== Database URL normalization checks =="
(cd "$BACKEND" && "$PY" tests/test_database_url_normalization.py)

echo "== Admin provisioning checks =="
(cd "$BACKEND" && "$PY" tests/test_admin_registration.py)

echo "== Revocation cleanup checks =="
(cd "$BACKEND" && "$PY" tests/test_revocation_cleanup.py)

echo "== Municipal integration checks =="
(cd "$BACKEND" && "$PY" tests/test_municipal_integration.py)

echo "== Security hardening checks =="
(cd "$BACKEND" && "$PY" tests/test_security_hardening.py)

echo "== Cloud storage public URL checks =="
(cd "$BACKEND" && "$PY" tests/test_storage_public_url.py)

echo "== Optional AI dependency split checks =="
(cd "$BACKEND" && "$PY" tests/test_optional_ai_dependencies.py)

if [[ "${1:-}" == "--server" ]]; then
  echo "== Starting backend =="
  cd "$BACKEND"
  "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 >/tmp/ai_smart_local_agent_uvicorn.log 2>&1 &
  SERVER_PID=$!

  echo "== Waiting for health endpoint =="
  READY=0
  for _ in $(seq 1 30); do
    if curl -sf http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
      READY=1
      break
    fi
    sleep 1
  done
  if [[ "$READY" != "1" ]]; then
    echo "Backend did not become ready. Last log lines:"
    tail -n 40 /tmp/ai_smart_local_agent_uvicorn.log || true
    exit 1
  fi

  echo "== API smoke tests =="
  "$PY" "$BACKEND/tests/smoke_test.py"
elif [[ "${1:-}" == "--fallback" ]]; then
  echo "== Gemini fallback / rate-limit tests =="
  cd "$BACKEND"
  "$PY" "$BACKEND/tests/test_fallback.py"
fi

echo "All checks finished."
