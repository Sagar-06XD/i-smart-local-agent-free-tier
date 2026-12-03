"""Focused hardening checks for JWT claims, passwords and upload MIME types.

Run from backend/: .venv/bin/python tests/test_security_hardening.py
No network calls or persistent data changes are made.
"""

import asyncio
import base64
import io
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import PropertyMock, patch

import jwt
from fastapi import HTTPException, UploadFile
from pydantic import ValidationError
from starlette.datastructures import Headers

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core import config as config_module  # noqa: E402
from app.core import security as security_module  # noqa: E402
from app.core.config import settings, validate_production_settings  # noqa: E402
from app.core.errors import redact_sensitive  # noqa: E402
from app.modules.auth.schemas import RegisterRequest  # noqa: E402
from app.modules.storage import service as storage_service  # noqa: E402

checks = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append(bool(condition))
    print("[PASS] " + name if condition else "[FAIL] " + name + ("" if condition else " — " + detail))


def test_jwt_claims() -> None:
    valid = security_module.create_access_token("hardening-user")
    payload = security_module.decode_access_token(valid)
    check("issued tokens carry a revocable jti", bool(payload.get("jti")), payload)

    legacy_payload = {
        "sub": "hardening-user",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "type": "access",
    }
    legacy = jwt.encode(
        legacy_payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )
    try:
        security_module.decode_access_token(legacy)
        check("JWT without jti is rejected", False, "decode unexpectedly succeeded")
    except HTTPException as exc:
        check("JWT without jti is rejected", exc.status_code == 401, exc.detail)


def test_password_length() -> None:
    base = {
        "email": "hardening@example.invalid",
        "full_name": "Hardening Check",
    }
    try:
        RegisterRequest(password="a" * 72, **base)
        check("72-byte password is accepted", True)
    except ValidationError as exc:
        check("72-byte password is accepted", False, str(exc)[:200])

    try:
        RegisterRequest(password="a" * 73, **base)
        check("password beyond bcrypt limit is rejected", False, "validation unexpectedly passed")
    except ValidationError:
        check("password beyond bcrypt limit is rejected", True)


def _cloud_upload(content: bytes, filename: str, client_type: str = "text/html") -> dict:
    """Run save_upload with cloud storage stubbed and capture what would be stored."""
    captured: dict = {}

    def fake_save_cloud(name: str, body: bytes, content_type: str) -> str:
        captured.update(name=name, size=len(body), content_type=content_type)
        return "/uploads/" + name

    async def run() -> None:
        upload = UploadFile(
            io.BytesIO(content),
            filename=filename,
            headers=Headers({"content-type": client_type}),
        )
        with patch.object(
            type(settings), "cloud_storage_enabled", new_callable=PropertyMock, return_value=True
        ), patch.object(
            type(settings), "supabase_storage_enabled", new_callable=PropertyMock, return_value=False
        ), patch.object(storage_service, "_save_cloud", side_effect=fake_save_cloud):
            await storage_service.save_upload(upload)

    try:
        asyncio.run(run())
    except HTTPException as exc:
        captured["error_status"] = exc.status_code
    return captured


def test_upload_mime() -> None:
    check(
        "JPEG suffix maps to image/jpeg",
        storage_service._content_type_for_name("photo.JPEG") == "image/jpeg",
    )
    check(
        "PNG suffix maps to image/png",
        storage_service._content_type_for_name("photo.png") == "image/png",
    )
    try:
        storage_service._new_name("payload.html")
        check("unsupported upload suffix is rejected", False, "validation unexpectedly passed")
    except HTTPException as exc:
        check("unsupported upload suffix is rejected", exc.status_code == 400, exc.detail)

    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 32
    webp = b"RIFF" + b"\x24\x00\x00\x00" + b"WEBP" + b"\x00" * 32

    good = _cloud_upload(png, "client-claims-html.png", "text/html")
    check("valid PNG content is accepted", "error_status" not in good, good)
    check("cloud upload MIME ignores client Content-Type", good.get("content_type") == "image/png", good)
    check("stored upload keeps the validated suffix", good.get("name", "").endswith(".png"), good)

    jpeg_result = _cloud_upload(jpeg, "photo.jpg", "application/octet-stream")
    check("valid JPEG content is accepted", jpeg_result.get("content_type") == "image/jpeg", jpeg_result)
    webp_result = _cloud_upload(webp, "photo.webp", "text/plain")
    check("valid WebP content is accepted", webp_result.get("content_type") == "image/webp", webp_result)

    fake = _cloud_upload(b"<script>alert(1)</script>", "payload.png")
    check("non-image bytes with image suffix are rejected", fake.get("error_status") == 400, fake)
    mismatch = _cloud_upload(png, "photo.jpg")
    check("content/extension mismatch is rejected", mismatch.get("error_status") == 400, mismatch)


def test_production_jwt_secret() -> None:
    """Production must reject missing/weak secrets instead of generating one."""
    with tempfile.TemporaryDirectory() as tmp:
        env_path = Path(tmp) / ".env"
        placeholder = (
            "APP_ENV=production\nJWT_SECRET_KEY=replace-with-a-strong-random-secret-key\n"
        )
        env_path.write_text(placeholder, encoding="utf-8")
        with patch.object(config_module, "ENV_PATH", env_path), patch.dict(
            os.environ, {"APP_ENV": "production"}, clear=False
        ):
            config_module._ensure_env_defaults()
        check(
            "production .env is not rewritten with a generated secret",
            env_path.read_text(encoding="utf-8") == placeholder,
        )

        env_path.write_text("APP_ENV=production\n", encoding="utf-8")
        with patch.object(config_module, "ENV_PATH", env_path), patch.dict(
            os.environ, {}, clear=True
        ):
            config_module._ensure_env_defaults()
        check(
            "production .env does not receive an auto-generated secret",
            "JWT_SECRET_KEY" not in env_path.read_text(encoding="utf-8"),
        )

    with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
        prod = config_module.Settings()
    check("production Settings does not silently generate a JWT secret", prod.jwt_secret_key == "")
    problems = validate_production_settings(prod)
    check(
        "missing production JWT secret is rejected",
        any("JWT_SECRET_KEY" in item for item in problems),
        " | ".join(problems),
    )

    for label, secret in (
        ("weak", "short"),
        ("placeholder", "replace-with-a-strong-random-secret-key"),
    ):
        with patch.dict(
            os.environ, {"APP_ENV": "production", "JWT_SECRET_KEY": secret}, clear=True
        ):
            candidate = config_module.Settings()
        problems = validate_production_settings(candidate)
        check(
            label + " production JWT secret is rejected",
            any("JWT_SECRET_KEY" in item for item in problems),
            " | ".join(problems),
        )


def test_log_redaction() -> None:
    # Build the JWT shape at runtime so the source file never contains a token.
    jwt_header = base64.urlsafe_b64encode(b'{"alg":"HS256"}').decode("ascii").rstrip("=")
    jwt_payload = base64.urlsafe_b64encode(b'{"sub":"x"}').decode("ascii").rstrip("=")
    jwt_token = jwt_header + "." + jwt_payload + ".signature"
    sample = (
        "Authorization: Bearer " + jwt_token + " "
        'password=hunter2 api_key="abc123XYZ" '
        "postgres://admin:dbpass@db.internal:5432/app "
        "resident@example.invalid phone=+91 98765 43210 "
        "ghp_abcdefghijklmnopqrstuvwxyz"
    )
    redacted = redact_sensitive(sample)
    secrets_to_hide = (
        ("JWT header", jwt_header),
        ("password", "hunter2"),
        ("API key", "abc123XYZ"),
        ("URL password", "dbpass"),
        ("email", "resident@example.invalid"),
        ("phone number", "98765 43210"),
        ("GitHub token shape", "ghp_abcdefghijklmnopqrstuvwxyz"),
    )
    for label, secret in secrets_to_hide:
        check("log redaction removes " + label, secret not in redacted, redacted)
    check("log redaction leaves a redaction marker", "[REDACTED" in redacted, redacted)

    source = (BACKEND_DIR / "app" / "core" / "errors.py").read_text(encoding="utf-8")
    check("unhandled errors no longer log tracebacks", "exc_info=True" not in source)


def main() -> int:
    test_jwt_claims()
    test_production_jwt_secret()
    test_password_length()
    test_upload_mime()
    test_log_redaction()
    passed = sum(checks)
    print("{}/{} security hardening checks passed".format(passed, len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
