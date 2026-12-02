#!/bin/bash
# AI SMART LOCAL AGENT — local server launcher.
#
# This script NEVER opens a browser, Chrome, or any URL. It only starts or stops
# the existing local servers:
#   ./start_website.command         start servers if needed (no browser)
#   ./start_website.command stop    stop servers started by this launcher
#
# To view the site, open Chrome yourself and type the URL in the address bar:
#   http://127.0.0.1:8080/index.html

set -u

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT" || exit 1

URL="http://127.0.0.1:8080/index.html"
STARTER="$ROOT/scripts/start_local.sh"
PID_FILE="$ROOT/.start_website.pid"
PORT_PID_FILE="$ROOT/.start_website.ports"
LOG_FILE="$ROOT/.start_website.log"
FRONTEND_PORT=8080
BACKEND_PORT=8000

is_number() {
  case "${1:-}" in
    ''|*[!0-9]*) return 1 ;;
    *) return 0 ;;
  esac
}

port_listening() {
  lsof -nP -iTCP:"$1" -sTCP:LISTEN -t 2>/dev/null | grep -q .
}

recorded_port_pids() {
  {
    lsof -nP -iTCP:"$BACKEND_PORT" -sTCP:LISTEN -t 2>/dev/null
    lsof -nP -iTCP:"$FRONTEND_PORT" -sTCP:LISTEN -t 2>/dev/null
  } | sort -u
}

is_recorded_port_pid() {
  recorded_port_pids | grep -qx "${1:-}"
}

is_our_supervisor() {
  [ -n "${1:-}" ] && ps -p "$1" -o command= 2>/dev/null | grep -q 'scripts/start_local.sh'
}

save_launcher_state() {
  local supervisor_pid="$1"
  echo "$supervisor_pid" > "$PID_FILE"
  recorded_port_pids > "$PORT_PID_FILE"
}

stop_servers() {
  local pid found=0

  if [ -f "$PID_FILE" ]; then
    read -r pid < "$PID_FILE" 2>/dev/null || pid=""
    if is_number "$pid" && kill -0 "$pid" 2>/dev/null && is_our_supervisor "$pid"; then
      kill "$pid" 2>/dev/null || true
      found=1
    fi
  fi

  if [ -f "$PORT_PID_FILE" ]; then
    while read -r pid; do
      is_number "$pid" || continue
      if is_recorded_port_pid "$pid" && kill -0 "$pid" 2>/dev/null; then
        kill "$pid" 2>/dev/null || true
        found=1
      fi
    done < "$PORT_PID_FILE"
  fi

  sleep 2

  # Only force-kill PIDs this launcher recorded that still own our ports.
  if [ -f "$PORT_PID_FILE" ]; then
    while read -r pid; do
      is_number "$pid" || continue
      if is_recorded_port_pid "$pid" && kill -0 "$pid" 2>/dev/null; then
        kill -9 "$pid" 2>/dev/null || true
      fi
    done < "$PORT_PID_FILE"
  fi

  rm -f "$PID_FILE" "$PORT_PID_FILE"

  if [ "$found" -eq 1 ]; then
    echo "Stopped AI Smart Local Agent servers."
  else
    echo "No launcher-managed servers were running."
  fi
}

ACTION="${1:-}"
case "$ACTION" in
  stop)
    stop_servers
    exit 0
    ;;
  ""|open)
    # 'open' is accepted for compatibility but never launches a browser.
    ;;
  *)
    echo "Usage: $0 [stop]" >&2
    exit 2
    ;;
esac

if port_listening "$FRONTEND_PORT"; then
  echo "AI Smart Local Agent is already running on port $FRONTEND_PORT."
else
  launcher_pid=""
  if [ -f "$PID_FILE" ]; then
    read -r launcher_pid < "$PID_FILE" 2>/dev/null || launcher_pid=""
  fi

  if is_number "$launcher_pid" && kill -0 "$launcher_pid" 2>/dev/null && is_our_supervisor "$launcher_pid"; then
    echo "Launcher is already running (PID $launcher_pid)."
    echo "Waiting for port $FRONTEND_PORT."
    for _ in $(seq 1 20); do
      port_listening "$FRONTEND_PORT" && break
      sleep 1
    done
  else
    echo "Starting AI Smart Local Agent servers in the background..."

    # Put the supervisor in its own session so closing Finder/Terminal cannot
    # send SIGHUP to the servers. No browser is involved.
    nohup python3 -c 'import os,sys; os.setsid(); os.execvp(sys.argv[1], sys.argv[1:])' \
      bash "$STARTER" >> "$LOG_FILE" 2>&1 < /dev/null &
    launcher_pid=$!
    echo "$launcher_pid" > "$PID_FILE"

    for _ in $(seq 1 20); do
      port_listening "$FRONTEND_PORT" && port_listening "$BACKEND_PORT" && break
      sleep 1
    done

    if ! port_listening "$FRONTEND_PORT" || ! port_listening "$BACKEND_PORT"; then
      echo "Startup failed. Check $LOG_FILE"
      exit 1
    fi

    save_launcher_state "$launcher_pid"
  fi
fi

echo "Servers ready at $URL"
if [ "$ACTION" = "open" ]; then
  echo "Automatic browser opening is disabled. Open Chrome yourself and enter the URL."
else
  echo "No browser was opened. Open Chrome yourself and enter the URL above."
fi

# Best-effort: close only the Terminal window created by Finder for this
# .command file. Manual Terminal runs are left alone.
if [ "${TERM_PROGRAM:-}" = "Apple_Terminal" ] && \
   [ "$(ps -p "$PPID" -o comm= 2>/dev/null | tr -d ' ')" = "login" ]; then
  osascript -e 'tell application "Terminal" to close front window' >/dev/null 2>&1 || true
fi

exit 0
