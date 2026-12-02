"""Checks for managed PostgreSQL URL normalization.

Run from backend/: .venv/bin/python tests/test_database_url_normalization.py

The test imports only the pure URL-normalization helper. APP_ENV=production is
set before the import so the development-only .env writer is skipped.
"""

import os
from pathlib import Path
import sys

os.environ.setdefault("APP_ENV", "production")

TEST_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(TEST_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(TEST_BACKEND_DIR))

from app.core.config import normalize_sql_database_url  # noqa: E402

checks = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append(bool(condition))
    print("[PASS] " + name if condition else "[FAIL] " + name + ("" if condition else " — " + detail))


def main() -> int:
    direct = (
        "postgresql://appuser:p%40ss@ep-cool-name-123456.us-east-2.aws.neon.tech/"
        "smart_local_agent?sslmode=require&channel_binding=require"
    )
    normalized = normalize_sql_database_url(direct)
    check(
        "plain postgresql URL uses the asyncpg driver",
        normalized.startswith("postgresql+asyncpg://"),
        normalized,
    )
    check(
        "credentials and host are preserved",
        "appuser:p%40ss@ep-cool-name-123456.us-east-2.aws.neon.tech/" in normalized,
        normalized,
    )
    check(
        "sslmode becomes asyncpg ssl",
        "ssl=require" in normalized and "sslmode" not in normalized,
        normalized,
    )
    check(
        "unsupported channel_binding is removed",
        "channel_binding" not in normalized,
        normalized,
    )
    check(
        "direct endpoint keeps the statement cache",
        "prepared_statement_cache_size" not in normalized,
        normalized,
    )

    pooled = normalize_sql_database_url(
        "postgresql://appuser:secret@ep-cool-name-123456-pooler.us-east-2.aws.neon.tech/"
        "smart_local_agent?sslmode=require&channel_binding=require"
    )
    check(
        "pooled endpoint keeps SQLAlchemy's prepared-statement cache",
        "prepared_statement_cache_size" not in pooled,
        pooled,
    )
    check(
        "pooled endpoint still requires TLS",
        "ssl=require" in pooled and "sslmode" not in pooled,
        pooled,
    )

    explicit_cache = normalize_sql_database_url(
        "postgresql://user:pass@ep-x-pooler.example.test/db"
        "?sslmode=verify-full&prepared_statement_cache_size=25"
    )
    check(
        "explicit pool cache setting is preserved",
        "prepared_statement_cache_size=25" in explicit_cache
        and explicit_cache.count("prepared_statement_cache_size=") == 1,
        explicit_cache,
    )
    check(
        "verify-full TLS mode is preserved",
        "ssl=verify-full" in explicit_cache,
        explicit_cache,
    )

    legacy = normalize_sql_database_url("postgres://user:pass@db.internal:5432/appdb")
    check(
        "legacy postgres scheme is upgraded",
        legacy == "postgresql+asyncpg://user:pass@db.internal:5432/appdb",
        legacy,
    )

    sqlite = "sqlite+aiosqlite:///./local_agent.db"
    check(
        "SQLite URLs are unchanged",
        normalize_sql_database_url(sqlite) == sqlite,
        normalize_sql_database_url(sqlite),
    )

    unrelated = normalize_sql_database_url(
        "postgresql+asyncpg://user:pass@db.internal:5432/appdb?application_name=smartagent"
    )
    check(
        "unrelated query parameters are preserved",
        "application_name=smartagent" in unrelated,
        unrelated,
    )

    passed = sum(checks)
    print("{}/{} database URL normalization checks passed".format(passed, len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
