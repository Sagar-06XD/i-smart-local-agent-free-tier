#!/usr/bin/env bash
# AI SMART LOCAL AGENT — container entrypoint.
# "migrate" runs the one-off schema step; "serve" only starts application workers.
set -euo pipefail

cd /app/backend

PY="${PYTHON_BIN:-python}"
ACTION="${1:-serve}"

case "$ACTION" in
  migrate)
    if [ "$#" -gt 0 ]; then
      shift
    fi
    exec "$PY" -m app.scripts.migrate_db "$@"
    ;;
  serve)
    if [ "$#" -gt 0 ]; then
      shift
    fi
    # Default to one worker: the free-tier target has 512 MB RAM and the
    # optional PyTorch stack is not installed. Raise this only with more memory.
    WORKERS="${WEB_CONCURRENCY:-1}"
    LISTEN_PORT="${PORT:-8000}"

    UVICORN_ARGS=(
      -m uvicorn app.main:app
      --host 0.0.0.0
      --port "$LISTEN_PORT"
      --workers "$WORKERS"
    )

    # Application code only trusts forwarded headers when explicitly enabled.
    # Fail closed instead of silently relying on uvicorn's loopback default.
    case "${TRUST_PROXY_HEADERS:-false}" in
      1|[Tt][Rr][Uu][Ee]|[Yy][Ee][Ss]|[Oo][Nn])
        trust_proxy_headers=true
        ;;
      *)
        trust_proxy_headers=false
        ;;
    esac

    if [ "$trust_proxy_headers" = true ]; then
      FORWARDED_IPS="${FORWARDED_ALLOW_IPS:-}"
      if [ -z "$FORWARDED_IPS" ]; then
        echo "FORWARDED_ALLOW_IPS must be set when TRUST_PROXY_HEADERS=true" >&2
        exit 2
      fi

      NORMALIZED_IPS="$(printf '%s' "$FORWARDED_IPS" | tr -d '[:space:]')"
      case "$NORMALIZED_IPS" in
        *[Rr][Ee][Pp][Ll][Aa][Cc][Ee]*|*[Cc][Hh][Aa][Nn][Gg][Ee][Mm][Ee]*|*[Pp][Ll][Aa][Cc][Ee][Hh][Oo][Ll][Dd][Ee][Rr]*)
          echo "FORWARDED_ALLOW_IPS must be replaced with a real proxy CIDR" >&2
          exit 2
          ;;
      esac

      loopback_only=true
      IFS=',' read -r -a PROXY_CIDRS <<< "$NORMALIZED_IPS"
      for cidr in "${PROXY_CIDRS[@]}"; do
        if [ -z "$cidr" ]; then
          echo "FORWARDED_ALLOW_IPS contains an empty proxy CIDR" >&2
          exit 2
        fi
        case "$cidr" in
          127.*|::1|::1/*|localhost)
            ;;
          *)
            loopback_only=false
            break
            ;;
        esac
      done
      if [ "$loopback_only" = true ]; then
        echo "FORWARDED_ALLOW_IPS must not be loopback-only when TRUST_PROXY_HEADERS=true" >&2
        exit 2
      fi

      UVICORN_ARGS+=(
        --proxy-headers
        --forwarded-allow-ips "$FORWARDED_IPS"
      )
    fi

    exec "$PY" "${UVICORN_ARGS[@]}" "$@"
    ;;
  *)
    echo "Usage: docker-entrypoint.sh [migrate|serve]" >&2
    exit 2
    ;;
esac
