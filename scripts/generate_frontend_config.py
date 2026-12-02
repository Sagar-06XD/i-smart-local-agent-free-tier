#!/usr/bin/env python3
"""Bake SMART_API_BASE_URL into the existing frontend config file.

This is a deployment helper, not a build system: it updates the single line in
`frontend/scripts/core/config.js` that holds the configured API origin. It does
not rewrite the runtime resolver or any application code.

Usage:
    SMART_API_BASE_URL=https://api.example.com python3 scripts/generate_frontend_config.py
    # Clear the override and return to same-origin / local-dev behaviour:
    python3 scripts/generate_frontend_config.py --clear
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "frontend" / "scripts" / "core" / "config.js"
MARKER = "var configured ="


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--clear", action="store_true", help="Remove the baked API origin override."
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="API origin to bake in (overrides SMART_API_BASE_URL).",
    )
    args = parser.parse_args()

    if not TARGET.is_file():
        print("Frontend config not found: {}".format(TARGET.relative_to(ROOT)))
        return 1

    import os

    raw = "" if args.clear else (args.base_url if args.base_url is not None else os.getenv("SMART_API_BASE_URL", ""))
    value = raw.strip().rstrip("/")
    replacement = "  {} {}; // GENERATED from SMART_API_BASE_URL\n".format(
        MARKER, json.dumps(value)
    )

    lines = TARGET.read_text(encoding="utf-8").splitlines(keepends=True)
    updated = [replacement if MARKER in line else line for line in lines]
    TARGET.write_text("".join(updated), encoding="utf-8")
    print("Updated frontend/scripts/core/config.js ({}).".format("override set" if value else "override cleared"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
