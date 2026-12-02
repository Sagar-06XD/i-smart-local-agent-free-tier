"""
Static validation for the frontend of AI SMART LOCAL AGENT.

Run from anywhere:
    python3 backend/tests/validate_frontend.py

Checks (no third-party dependencies):
1. Every local <script src> / <link rel=stylesheet href> points to an existing file.
2. Every static data-i18n / data-i18n-placeholder key exists in BOTH i18n languages.
3. No obvious API keys or JWT secrets are embedded in frontend source.
4. Expected module files and shared script hooks are present.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
I18N_PATH = FRONTEND / "scripts" / "core" / "i18n.js"

EXPECTED_FILES = [
    "index.html",
    "pages/map.html",
    "pages/report.html",
    "pages/login.html",
    "pages/register.html",
    "pages/localai.html",
    "pages/dashboard.html",
    "pages/admin.html",
    "scripts/core/config.js",
    "scripts/core/api.js",
    "scripts/core/session.js",
    "scripts/core/i18n.js",
    "scripts/components/navbar.js",
    "scripts/components/auth-nav.js",
    "scripts/ai/localai-service.js",
    "scripts/ai/localai-chat.js",
    "scripts/auth/auth.js",
    "scripts/complaints/report.js",
    "scripts/municipal/status.js",
    "scripts/dashboard/dashboard.js",
    "scripts/dashboard/admin.js",
    "scripts/gis/map.js",
    "styles/tokens.css",
    "styles/base.css",
    "styles/forms.css",
    "styles/admin.css",
]

SECRET_PATTERNS = [
    (re.compile(r"AIza[0-9A-Za-z_\-]{20,}"), "Google/Gemini-style API key"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\."), "JWT token"),
    (re.compile(r"(?i)gemini_api_key\s*[:=]\s*[\"'][^\"']{12,}[\"']"), "hard-coded Gemini key"),
    (re.compile(r"(?i)jwt_secret_key\s*[:=]\s*[\"'][^\"']{12,}[\"']"), "hard-coded JWT secret"),
]

SCRIPT_SRC = re.compile(r"<script\b[^>]*\bsrc\s*=\s*[\"']([^\"']+)[\"']", re.I)
LINK_HREF = re.compile(r"<link\b[^>]*\bhref\s*=\s*[\"']([^\"']+)[\"']", re.I)
I18N_ATTR = re.compile(r"data-i18n(?:-placeholder|-aria-label|-title)?\s*=\s*[\"']([^\"']+)[\"']")
JS_T_CALL = re.compile(r"\bt\(\s*[\"']([a-z0-9_]+)[\"']\s*\)")
HARDCODED_API = re.compile(r"https?://(?:127\.0\.0\.1|localhost):8000")


def language_blocks(text):
    """Return the set of keys declared in each language of i18n.js."""
    en_start = text.find("en: {")
    hi_start = text.find("hi: {")
    if en_start == -1 or hi_start == -1:
        return set(), set()
    en_block = text[en_start:hi_start]
    hi_block = text[hi_start:]
    key_re = re.compile(r"^\s{4,}([a-zA-Z0-9_]+):", re.M)
    return set(key_re.findall(en_block)), set(key_re.findall(hi_block))


def main():
    failures = []

    if not I18N_PATH.exists():
        print("FAIL i18n.js not found")
        return 1

    i18n_text = I18N_PATH.read_text(encoding="utf-8")
    en_keys, hi_keys = language_blocks(i18n_text)
    print("i18n keys: en={} hi={}".format(len(en_keys), len(hi_keys)))

    for relative in EXPECTED_FILES:
        if not (FRONTEND / relative).exists():
            failures.append("missing expected file: frontend/" + relative)

    html_files = [FRONTEND / "index.html"] + sorted((FRONTEND / "pages").glob("*.html"))
    used_keys = set()

    for html in html_files:
        text = html.read_text(encoding="utf-8")
        config_at = text.find("core/config.js")
        api_at = text.find("core/api.js")
        session_at = text.find("core/session.js")
        if config_at == -1:
            failures.append("{}: missing core/config.js".format(html.relative_to(ROOT)))
        elif (api_at != -1 and config_at > api_at) or (session_at != -1 and config_at > session_at):
            failures.append("{}: core/config.js must load before api/session".format(html.relative_to(ROOT)))
        for pattern in (SCRIPT_SRC, LINK_HREF):
            for raw in pattern.findall(text):
                if re.match(r"^(https?:|//|#|data:|mailto:)", raw):
                    continue
                target = (html.parent / raw.split("?", 1)[0].split("#", 1)[0]).resolve()
                if not target.exists():
                    failures.append("{}: missing local asset {}".format(html.relative_to(ROOT), raw))
        used_keys.update(I18N_ATTR.findall(text))
        if HARDCODED_API.search(text):
            failures.append("{}: hardcoded localhost API origin".format(html.relative_to(ROOT)))
        if "auth-nav-slot" not in text:
            failures.append("{}: missing .auth-nav-slot hook".format(html.relative_to(ROOT)))

    for js in FRONTEND.rglob("*.js"):
        text = js.read_text(encoding="utf-8")
        used_keys.update(JS_T_CALL.findall(text))
        # config.js is the single sanctioned place for the local dev fallback.
        if HARDCODED_API.search(text) and js.name != "config.js":
            failures.append("{}: hardcoded localhost API origin".format(js.relative_to(ROOT)))
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(text):
                failures.append("{}: possible {} in frontend source".format(js.relative_to(ROOT), label))

    for key in sorted(used_keys):
        if key not in en_keys:
            failures.append("i18n key missing in EN: " + key)
        if key not in hi_keys:
            failures.append("i18n key missing in HI: " + key)

    if failures:
        print("\n{} validation issue(s):".format(len(failures)))
        for item in failures:
            print(" - " + item)
        return 1

    print("PASS frontend static validation ({} HTML pages checked)".format(len(html_files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
