"""
Verify expired revocation rows are pruned while active ones are preserved.

Run from backend/: .venv/bin/python tests/test_revocation_cleanup.py
Uses an isolated in-memory database; no project data is touched.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

TEST_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(TEST_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(TEST_BACKEND_DIR))

from app.db.sql_models import RevokedToken, prune_expired_revocations  # noqa: E402

checks = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append(bool(condition))
    print("[PASS] " + name if condition else "[FAIL] " + name + ("" if condition else " — " + detail))


def stamp(delta_days: int) -> str:
    moment = datetime.now(timezone.utc) + timedelta(days=delta_days)
    return moment.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def main() -> int:
    async def run() -> tuple:
        engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        async with engine.begin() as connection:
            await connection.run_sync(RevokedToken.__table__.create)
        factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
        async with factory() as session:
            session.add_all(
                [
                    RevokedToken(jti="expired", expires_at=stamp(-1), revoked_at=stamp(-2)),
                    RevokedToken(jti="active", expires_at=stamp(1), revoked_at=stamp(0)),
                ]
            )
            await session.commit()
            removed = await prune_expired_revocations(session)
            remaining = (await session.execute(select(RevokedToken.jti))).scalars().all()
        await engine.dispose()
        return removed, sorted(remaining)

    removed, remaining = asyncio.run(run())
    check("expired revocation row removed", removed == 1, str(removed))
    check("active revocation row preserved", remaining == ["active"], str(remaining))

    passed = sum(checks)
    print("{}/{} revocation cleanup checks passed".format(passed, len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
