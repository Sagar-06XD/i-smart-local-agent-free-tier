"""
Checks for production-safe admin provisioning.

Run from backend/: .venv/bin/python tests/test_admin_registration.py
"""

from pathlib import Path
import re
import subprocess
import sys
from types import SimpleNamespace

TEST_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(TEST_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(TEST_BACKEND_DIR))

from app.modules.auth.router import role_for_registration  # noqa: E402

checks = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append(bool(condition))
    print("[PASS] " + name if condition else "[FAIL] " + name + ("" if condition else " — " + detail))


def main() -> int:
    email = "admin@example.invalid"
    dev = SimpleNamespace(is_production=False, admin_emails=[email])
    prod = SimpleNamespace(is_production=True, admin_emails=[email])

    check("local ADMIN_EMAILS bootstrap still works", role_for_registration(email, dev) == "admin")
    check(
        "production registration cannot self-grant admin",
        role_for_registration(email, prod) == "citizen",
    )
    check(
        "unlisted emails remain citizens",
        role_for_registration("someone@example.invalid", dev) == "citizen",
    )

    result = subprocess.run(
        [sys.executable, "-m", "app.scripts.create_admin", "--help"],
        cwd=TEST_BACKEND_DIR,
        capture_output=True,
        text=True,
    )
    help_text = result.stdout
    check(
        "create_admin exposes secure password env option",
        result.returncode == 0 and "--password-env" in help_text,
        help_text[:200],
    )
    check(
        "create_admin has no CLI password argument",
        re.search(r"--password(?:\s|$)", help_text) is None,
    )

    passed = sum(checks)
    print("{}/{} admin provisioning checks passed".format(passed, len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
