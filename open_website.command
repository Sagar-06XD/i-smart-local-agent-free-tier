#!/bin/bash
# AI SMART LOCAL AGENT — local server launcher (manual double-click file).
#
# This file NEVER opens a browser. Double-clicking it only starts the existing
# local servers if they are not already running. After it finishes, open Chrome
# yourself and type this in the address bar:
#   http://127.0.0.1:8080/index.html
#
# To stop the servers, run in Terminal from this repository's root folder:
#   ./start_website.command stop

set -u

ROOT="$(cd "$(dirname "$0")" && pwd)"
exec bash "$ROOT/start_website.command"
