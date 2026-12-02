"""
Create a consistent, timestamped backup of the configured SQLite database.

Usage (from backend/):
    .venv/bin/python -m app.scripts.backup_db --label pre-production

Only the resulting backup path is printed on stdout. Connection strings and
other settings are never displayed. Non-SQLite databases are not copied here:
use the engine's native backup tool (for example ``pg_dump``) instead.
"""

import argparse
import re
import shutil
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings, sqlite_file_path  # noqa: E402


def _sqlite_path(url: str) -> Path:
    """Resolve the configured SQLite file without exposing the connection URL."""
    if not url.startswith("sqlite"):
        raise ValueError("SQL_DATABASE_URL is not SQLite; use the native backup tool instead.")
    candidate = sqlite_file_path(url, BACKEND_DIR)
    if candidate is None:
        raise ValueError("SQLite database file not found or in-memory; nothing to back up.")
    return candidate


def create_backup(label: Optional[str] = None) -> Path:
    """Write a verified snapshot to backend/backups/ and return its path."""
    source = _sqlite_path(settings.sql_database_url)
    if not source.is_file():
        raise FileNotFoundError("SQLite database file not found; nothing to back up.")

    safe_label = re.sub(r"[^A-Za-z0-9._-]+", "-", (label or "").strip())
    safe_label = safe_label.strip("-")[:40] or "manual"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    backup_dir = BACKEND_DIR / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    target = backup_dir / "local_agent.{}-{}.db".format(safe_label, stamp)
    suffix = 2
    while target.exists():
        target = backup_dir / "local_agent.{}-{}-{}.db".format(safe_label, stamp, suffix)
        suffix += 1

    temporary = target.with_name(target.name + ".tmp")
    try:
        # The online backup API yields a consistent snapshot even while the
        # API is running; mode=ro guarantees the source file is untouched.
        source_uri = source.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(source_uri, uri=True)) as reader:
            with closing(sqlite3.connect(str(temporary))) as writer:
                reader.backup(writer)
        with closing(sqlite3.connect(str(temporary))) as check:
            result = check.execute("PRAGMA integrity_check").fetchone()
        if not result or str(result[0]).lower() != "ok":
            raise RuntimeError("Backup integrity check failed; no backup was kept.")
        shutil.move(str(temporary), str(target))
    finally:
        if temporary.exists():
            temporary.unlink()
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up the configured SQLite database.")
    parser.add_argument("--label", default="manual", help="Short label used in the backup filename.")
    args = parser.parse_args()

    try:
        target = create_backup(args.label)
    except ValueError as exc:
        print("Backup skipped: {}".format(exc), file=sys.stderr)
        raise SystemExit(2)
    except FileNotFoundError as exc:
        print("Backup skipped: {}".format(exc), file=sys.stderr)
        raise SystemExit(2)
    except (sqlite3.Error, OSError, RuntimeError) as exc:
        # Only the exception class is shown: URLs may contain credentials.
        print("Backup failed ({}).".format(type(exc).__name__), file=sys.stderr)
        raise SystemExit(1)

    print(target)


if __name__ == "__main__":
    main()
