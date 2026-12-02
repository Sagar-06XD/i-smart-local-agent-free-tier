"""
Checks for SQLite URL resolution used by backups and smoke persistence tests.

Run from backend/: .venv/bin/python tests/test_db_helpers.py
"""

from pathlib import Path
import sys
import tempfile
import uuid

TEST_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(TEST_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(TEST_BACKEND_DIR))

from app.core.config import BACKEND_DIR, sqlite_file_path  # noqa: E402

checks = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append(bool(condition))
    print("[PASS] " + name if condition else "[FAIL] " + name + ("" if condition else " — " + detail))


def main() -> int:
    # Use an isolated file so the check works in a fresh checkout and never
    # depends on the developer's live local_agent.db.
    with tempfile.TemporaryDirectory() as temporary:
        base_dir = Path(temporary)
        filename = "backup_check_{}.db".format(uuid.uuid4().hex)
        (base_dir / filename).write_bytes(b"")

        relative = sqlite_file_path(
            "sqlite+aiosqlite:///./{}".format(filename), base_dir
        )
        check(
            "relative SQLite URL resolves to the local database",
            relative is not None and relative.name == filename and relative.is_file(),
            str(relative),
        )

        if relative is not None:
            absolute_url = "sqlite+aiosqlite:///" + str(relative)
            absolute = sqlite_file_path(absolute_url, base_dir)
            check(
                "absolute SQLite URL resolves to the same file",
                absolute == relative,
                str(absolute),
            )

    check(
        "in-memory SQLite URL is not treated as a backup file",
        sqlite_file_path("sqlite+aiosqlite:///:memory:", BACKEND_DIR) is None,
    )
    check(
        "non-SQLite URL is rejected",
        sqlite_file_path("postgresql+asyncpg://localhost/db", BACKEND_DIR) is None,
    )

    passed = sum(checks)
    print("{}/{} database helper checks passed".format(passed, len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
