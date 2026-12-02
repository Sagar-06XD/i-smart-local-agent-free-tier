"""
CLI to create or promote an administrator directly in the SQL database.

Usage (from backend/):
    .venv/bin/python -m app.scripts.create_admin \
        --email admin@example.com --full-name 'Admin Name'

The password is read from the ADMIN_PASSWORD environment variable, or from a
hidden prompt when that variable is absent. It is never accepted as a CLI
argument, printed, or stored in plaintext.
"""

import argparse
import asyncio
import os
import re
import sys
from getpass import getpass
from pathlib import Path
from typing import Optional

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.sql_models import AsyncSessionLocal, User, init_db  # noqa: E402

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


async def _upsert_admin(
    email: str,
    password: str,
    full_name: str,
    city: Optional[str],
    ward: Optional[str],
) -> bool:
    """Create or promote an admin; return True when a new row was created."""
    email = email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise ValueError("Invalid email address.")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")

    await init_db()
    created = False
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if user is None:
            import uuid

            user = User(id=str(uuid.uuid4()), email=email)
            session.add(user)
            created = True

        user.full_name = full_name.strip() or email.split("@", 1)[0]
        user.city = (city or settings.default_city).strip() or settings.default_city
        user.ward = ward or None
        user.password_hash = hash_password(password)
        user.role = "admin"
        user.is_active = True
        await session.commit()
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or promote an administrator account.")
    parser.add_argument("--email", required=True, help="Administrator email address.")
    parser.add_argument("--full-name", required=True, help="Display name for the administrator.")
    parser.add_argument("--city", default=settings.default_city, help="City (defaults to DEFAULT_CITY).")
    parser.add_argument("--ward", default=None, help="Optional ward.")
    parser.add_argument(
        "--password-env",
        default="ADMIN_PASSWORD",
        help="Environment variable holding the password (default: ADMIN_PASSWORD).",
    )
    args = parser.parse_args()

    password = os.getenv(args.password_env, "")
    if not password:
        try:
            password = getpass("New admin password: ")
        except (EOFError, KeyboardInterrupt):
            parser.error("Password input cancelled.")
    if not password:
        parser.error("Password must not be empty.")

    try:
        created = asyncio.run(
            _upsert_admin(args.email, password, args.full_name, args.city, args.ward)
        )
    except ValueError as exc:
        parser.error(str(exc))
        return

    action = "created" if created else "promoted to admin"
    print("Administrator account {}: {}".format(action, args.email.strip().lower()))


if __name__ == "__main__":
    main()
