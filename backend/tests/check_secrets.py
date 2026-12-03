"""
Repository secret scan for AI SMART LOCAL AGENT.

Run: python3 backend/tests/check_secrets.py

The real backend/.env and virtualenv are deliberately skipped. Placeholder
values in .env.example and documentation are allow-listed.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "uploads", "ml_cache", ".pytest_cache"}
SKIP_SUFFIXES = (".db", ".sqlite", ".sqlite3", ".pyc", ".png", ".jpg", ".jpeg", ".webp", ".pdf")
SKIP_FILES = {".env"}

PATTERNS = [
    ("Google/Gemini API key", re.compile(r"AIza[0-9A-Za-z_\-]{20,}")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("JWT token", re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}")),
    ("private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

ASSIGNMENT = re.compile(
    r"(?i)\b(gemini_api_key|jwt_secret_key|cloud_storage_secret_key)\b\s*[:=]\s*[\"']([^\"']*)[\"']"
)
PLACEHOLDERS = {
    "",
    "changeme",
    "replace-me",
    "your-gemini-api-key",
    "replace-with-a-strong-random-secret-key",
    "replace_with_strong_random_secret_key",
    "your-storage-secret-key",
    "your-storage-access-key",
    "your-supabase-anon-key",
    "your-supabase-service-role-key",
    "replace_with_supabase_anon_key",
    "replace_with_supabase_service_role_key",
    "os.getenv",
    "settings.",
    "None",
}


def scanned_files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        if path.name in SKIP_FILES or path.name.startswith(".env.") and path.name != ".env.example":
            continue
        if path.suffix.lower() in SKIP_SUFFIXES:
            continue
        yield path


def main():
    findings = []
    count = 0
    for path in scanned_files():
        count += 1
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, pattern in PATTERNS:
            if pattern.search(text):
                findings.append("{}: possible {}".format(path.relative_to(ROOT), label))
        for match in ASSIGNMENT.finditer(text):
            value = match.group(2).strip()
            # Skip string concatenation such as "KEY=" + secrets.token_urlsafe(...)
            if "\n" in value or "+" in value:
                continue
            if value.lower() not in PLACEHOLDERS and len(value) >= 12:
                findings.append("{}: hard-coded {}".format(path.relative_to(ROOT), match.group(1)))

    if findings:
        print("{} secret-scan finding(s):".format(len(findings)))
        for item in findings:
            print(" - " + item)
        return 1
    print("PASS secret scan ({} text files checked; backend/.env intentionally skipped)".format(count))
    return 0


if __name__ == "__main__":
    sys.exit(main())
