"""One-off SQL schema migration command for staged/production deployments.

Run this as a separate step before starting application workers:

    python -m app.scripts.migrate_db

Production database settings are validated before any schema work is attempted;
unrelated application settings are validated separately at startup. This module
never logs connection URLs, credentials or row contents. It is not executed by
Phase 1 verification.
"""

import asyncio
import logging
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings, validate_database_settings  # noqa: E402
from app.db.sql_models import engine, init_db  # noqa: E402

logger = logging.getLogger("smartagent.migrate")


async def _run() -> int:
    """Validate database settings, then apply the idempotent migration set once."""
    problems = validate_database_settings(settings)
    for problem in problems:
        logger.error("database_configuration: %s", problem)
    if settings.is_production and problems:
        logger.error("schema migration aborted: invalid production database configuration")
        return 1

    try:
        await init_db()
    except Exception as exc:
        logger.error("schema migration failed (%s).", type(exc).__name__)
        return 1
    finally:
        await engine.dispose()

    logger.info("schema migration step complete")
    return 0


def main() -> int:
    if len(sys.argv) > 1:
        print("Usage: python -m app.scripts.migrate_db", file=sys.stderr)
        return 2
    return asyncio.run(_run())


if __name__ == "__main__":
    sys.exit(main())
