"""Focused checks for cloud storage public URL handling.

Run from the repository root:
    python3 backend/tests/test_storage_public_url.py
"""
from __future__ import annotations

import ast
import asyncio
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("DEBUG", "true")

from fastapi import HTTPException  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.modules.storage import service as storage_service  # noqa: E402

checks = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append(bool(condition))
    label = "[PASS] " if condition else "[FAIL] "
    print(label + name + ("" if condition else " — " + detail))


class DummyUpload:
    def __init__(self, filename: str, content: bytes):
        self.filename = filename
        self._content = content
        self._offset = 0

    async def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            size = len(self._content) - self._offset
        chunk = self._content[self._offset : self._offset + size]
        self._offset += len(chunk)
        return chunk

    async def seek(self, offset: int) -> None:
        self._offset = max(0, min(offset, len(self._content)))


class CaptureClient:
    def __init__(self):
        self.put_calls = []

    def put_object(self, **kwargs):
        self.put_calls.append(kwargs)


def valid_png() -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def test_config_has_public_base_url() -> None:
    source = (BACKEND_DIR / "app/core/config.py").read_text(encoding="utf-8")
    check(
        "config defines CLOUD_STORAGE_PUBLIC_BASE_URL setting",
        'self.storage_public_base_url: str = _clean("CLOUD_STORAGE_PUBLIC_BASE_URL")' in source
        and '"CLOUD_STORAGE_PUBLIC_BASE_URL": ""' in source,
    )


def test_r2_public_base_separation() -> None:
    captured = {}
    client = CaptureClient()

    def fake_boto3_client(*args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return client

    fake_boto3 = SimpleNamespace(client=fake_boto3_client)
    with patch.dict(sys.modules, {"boto3": fake_boto3}), patch.multiple(
        settings,
        storage_provider="r2",
        storage_bucket="demo-bucket",
        storage_region="auto",
        storage_endpoint_url="https://accountid.r2.cloudflarestorage.com",
        storage_public_base_url="https://cdn.example.invalid/base/",
        storage_access_key="key",
        storage_secret_key="secret",
    ):
        url = storage_service._save_cloud("image.png", valid_png(), "image/png")

    check(
        "boto3 uses S3 API endpoint for R2",
        captured.get("kwargs", {}).get("endpoint_url") == "https://accountid.r2.cloudflarestorage.com",
        str(captured.get("kwargs")),
    )
    check(
        "returned R2 URL uses public base URL, not API endpoint",
        url.startswith("https://cdn.example.invalid/base/uploads/")
        and "r2.cloudflarestorage.com" not in url
        and "//uploads" not in url,
        url,
    )
    check("R2 upload key is normalized", client.put_calls[0]["Key"].startswith("uploads/"), str(client.put_calls))
    config = captured.get("kwargs", {}).get("config")
    check(
        "R2 disables unsupported full-object checksums",
        config is not None
        and getattr(config, "request_checksum_calculation", None) == "when_required"
        and getattr(config, "response_checksum_validation", None) == "when_required",
        str(config),
    )
    check(
        "R2 uses path-style bucket addressing",
        config is not None and getattr(config, "s3", {}).get("addressing_style") == "path",
        str(getattr(config, "s3", None)),
    )


def test_existing_s3_behavior_preserved() -> None:
    captured = {}
    client = CaptureClient()

    def fake_boto3_client(*args, **kwargs):
        captured["kwargs"] = kwargs
        return client

    fake_boto3 = SimpleNamespace(client=fake_boto3_client)
    with patch.dict(sys.modules, {"boto3": fake_boto3}), patch.multiple(
        settings,
        storage_provider="s3",
        storage_bucket="demo-bucket",
        storage_region="ap-south-1",
        storage_endpoint_url="",
        storage_public_base_url="",
        storage_access_key="key",
        storage_secret_key="secret",
    ):
        url = storage_service._save_cloud("image.png", valid_png(), "image/png")
    check(
        "AWS S3 URL format preserved when public base URL absent",
        url.startswith("https://demo-bucket.s3.ap-south-1.amazonaws.com/uploads/"),
        url,
    )
    check(
        "AWS S3 keeps the SDK default checksum behavior",
        captured.get("kwargs", {}).get("config") is None,
        str(captured.get("kwargs", {}).get("config")),
    )


def test_card_free_custom_s3_endpoint() -> None:
    """B2/Supabase use provider=s3 with a custom endpoint and public base URL."""
    captured = {}
    client = CaptureClient()

    def fake_boto3_client(*args, **kwargs):
        captured["kwargs"] = kwargs
        return client

    fake_boto3 = SimpleNamespace(client=fake_boto3_client)
    with patch.dict(sys.modules, {"boto3": fake_boto3}), patch.multiple(
        settings,
        storage_provider="s3",
        storage_bucket="demo-bucket",
        storage_region="us-west-004",
        storage_endpoint_url="https://s3.us-west-004.backblazeb2.com",
        storage_public_base_url="https://f004.backblazeb2.com/file/demo-bucket",
        storage_access_key="key",
        storage_secret_key="secret",
    ):
        url = storage_service._save_cloud("image.png", valid_png(), "image/png")

    check(
        "custom S3 endpoint uses public bucket URL",
        url.startswith("https://f004.backblazeb2.com/file/demo-bucket/uploads/"),
        url,
    )
    config = captured.get("kwargs", {}).get("config")
    check(
        "custom S3 endpoint disables unsupported full-object checksums",
        config is not None
        and getattr(config, "request_checksum_calculation", None) == "when_required"
        and getattr(config, "response_checksum_validation", None) == "when_required",
        str(config),
    )
    check(
        "custom S3 endpoint uses path-style bucket addressing",
        config is not None and getattr(config, "s3", {}).get("addressing_style") == "path",
        str(getattr(config, "s3", None)),
    )


def test_missing_or_invalid_public_base_for_custom_endpoint() -> None:
    client = CaptureClient()
    fake_boto3 = SimpleNamespace(client=lambda *args, **kwargs: client)

    with patch.dict(sys.modules, {"boto3": fake_boto3}), patch.multiple(
        settings,
        storage_provider="r2",
        storage_bucket="demo-bucket",
        storage_region="auto",
        storage_endpoint_url="https://accountid.r2.cloudflarestorage.com",
        storage_public_base_url="",
        storage_access_key="key",
        storage_secret_key="secret",
    ):
        try:
            storage_service._save_cloud("image.png", valid_png(), "image/png")
            check("missing R2 public base URL is rejected", False, "expected HTTPException")
        except HTTPException as exc:
            check("missing R2 public base URL returns 503", exc.status_code == 503, str(exc))

    with patch.dict(sys.modules, {"boto3": fake_boto3}), patch.multiple(
        settings,
        storage_provider="r2",
        storage_bucket="demo-bucket",
        storage_region="auto",
        storage_endpoint_url="https://accountid.r2.cloudflarestorage.com",
        storage_public_base_url="ftp://cdn.example.invalid",
        storage_access_key="key",
        storage_secret_key="secret",
    ):
        try:
            storage_service._save_cloud("image.png", valid_png(), "image/png")
            check("invalid public base URL is rejected", False, "expected HTTPException")
        except HTTPException as exc:
            check("invalid public base URL returns 503", exc.status_code == 503, str(exc))
            check(
                "invalid public base URL does not leak configured value",
                "ftp://cdn.example.invalid" not in str(exc.detail),
                str(exc.detail),
            )


def test_save_upload_uses_cloud_url_and_validation() -> None:
    async def run() -> None:
        from unittest.mock import PropertyMock

        upload = DummyUpload("photo.png", valid_png())
        with patch.object(type(storage_service.settings), "is_production", new=PropertyMock(return_value=False)), patch.object(
            type(storage_service.settings), "cloud_storage_enabled", new=PropertyMock(return_value=True)
        ), patch.object(storage_service, "_save_cloud", return_value="https://cdn.example.invalid/uploads/a.png") as save_cloud:
            url = await storage_service.save_upload(upload)
        check("save_upload returns cloud URL", url == "https://cdn.example.invalid/uploads/a.png", url)
        check("save_upload calls cloud save for enabled cloud storage", save_cloud.called)

        bad_upload = DummyUpload("photo.jpg", valid_png())
        try:
            await storage_service.save_upload(bad_upload)
            check("content/extension mismatch still rejected", False, "expected HTTPException")
        except HTTPException as exc:
            check("content/extension mismatch still rejected", exc.status_code == 400, str(exc))

    asyncio.run(run())


def test_docs_and_examples() -> None:
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    staging = (ROOT / "deploy/staging.env.example").read_text(encoding="utf-8")
    docs = (ROOT / "docs/PRODUCTION_READINESS.md").read_text(encoding="utf-8")
    free_tier = (ROOT / "deploy/free-tier.env.example").read_text(encoding="utf-8")
    free_tier_docs = (ROOT / "docs/FREE_TIER_DEPLOYMENT.md").read_text(encoding="utf-8")
    check(".env.example documents CLOUD_STORAGE_PUBLIC_BASE_URL", "CLOUD_STORAGE_PUBLIC_BASE_URL=" in env_example)
    check("staging env example documents CLOUD_STORAGE_PUBLIC_BASE_URL", "CLOUD_STORAGE_PUBLIC_BASE_URL=" in staging)
    check("production docs mention public base URL", "CLOUD_STORAGE_PUBLIC_BASE_URL" in docs)
    check("free-tier env example documents public base URL", "CLOUD_STORAGE_PUBLIC_BASE_URL=" in free_tier)
    check(
        "free-tier docs record the R2 payment-method blocker",
        "payment method" in free_tier_docs and "Backblaze B2" in free_tier_docs,
    )


def main() -> int:
    test_config_has_public_base_url()
    test_r2_public_base_separation()
    test_existing_s3_behavior_preserved()
    test_card_free_custom_s3_endpoint()
    test_missing_or_invalid_public_base_for_custom_endpoint()
    test_save_upload_uses_cloud_url_and_validation()
    test_docs_and_examples()
    passed = sum(checks)
    print("{}/{} storage public URL checks passed".format(passed, len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
