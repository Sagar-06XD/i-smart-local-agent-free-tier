"""Validated image upload service with S3-compatible or local filesystem storage."""

import logging
import uuid
from pathlib import Path
from typing import List
from urllib.parse import urlparse

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

logger = logging.getLogger(__name__)

_CHUNK_SIZE = 64 * 1024

# Content signatures (magic bytes) for the only image formats we accept.
# Validation is performed on the uploaded bytes, never on a client-supplied
# Content-Type header or on the filename extension alone.
def _is_jpeg(data: bytes) -> bool:
    return data.startswith(b"\xff\xd8\xff")


def _is_png(data: bytes) -> bool:
    return data.startswith(b"\x89PNG\r\n\x1a\n")


def _is_webp(data: bytes) -> bool:
    return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"


_CONTENT_SIGNATURES = {
    ".jpg": _is_jpeg,
    ".jpeg": _is_jpeg,
    ".png": _is_png,
    ".webp": _is_webp,
}


async def _read_limited(file: UploadFile) -> bytes:
    """Read at most ``max_upload_bytes`` plus one probe byte."""
    data = bytearray()
    while True:
        chunk = await file.read(_CHUNK_SIZE)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Image exceeds the maximum allowed size of {} MB.".format(
                    settings.max_upload_bytes // (1024 * 1024)
                ),
            )
    await file.seek(0)
    return bytes(data)


def _new_name(filename: str) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in settings.allowed_image_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image type. Allowed: {}.".format(
                ", ".join(sorted(settings.allowed_image_extensions))
            ),
        )
    return "{}{}".format(uuid.uuid4().hex, suffix)


def _content_type_for_name(name: str) -> str:
    """Derive the stored MIME type from the validated suffix, not client input."""
    suffix = Path(name or "").suffix.lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }[suffix]


def _validate_image_content(name: str, content: bytes) -> None:
    """Ensure the uploaded bytes really are the image type implied by the name."""
    suffix = Path(name or "").suffix.lower()
    matches = _CONTENT_SIGNATURES.get(suffix)
    if matches is None or not matches(content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded content does not match an allowed image type.",
        )


def _save_local(name: str, content: bytes) -> str:
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    target = settings.upload_dir / name
    target.write_bytes(content)
    return "/uploads/{}".format(name)


def _normalize_public_base_url(base_url: str) -> str:
    value = (base_url or "").strip()
    if not value:
        raise ValueError("missing")
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("invalid")
    if parsed.query or parsed.fragment or parsed.params or parsed.username or parsed.password:
        raise ValueError("invalid")
    path = "/".join(segment for segment in parsed.path.split("/") if segment)
    base = "{}://{}".format(parsed.scheme, parsed.netloc)
    if path:
        base = "{}/{}".format(base, path)
    return base


def _build_cloud_url(key: str) -> str:
    base_url = (getattr(settings, "storage_public_base_url", "") or "").strip()
    if base_url:
        try:
            normalized = _normalize_public_base_url(base_url)
        except ValueError:
            logger.error("cloud_storage_public_base_url_invalid")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Cloud storage public URL is not configured correctly.",
            )
        return "{}/{}".format(normalized, key.lstrip("/"))

    provider = (getattr(settings, "storage_provider", "") or "").strip().lower()
    endpoint_url = (getattr(settings, "storage_endpoint_url", "") or "").strip()
    if provider in ("r2", "minio") and endpoint_url:
        logger.error("cloud_storage_public_base_url_required")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cloud storage public URL is required for this storage provider.",
        )

    return "https://{}.s3.{}.amazonaws.com/{}".format(
        settings.storage_bucket, settings.storage_region, key.lstrip("/")
    )


def _cloud_client_config():
    """Return provider-specific boto3 config, or None for the SDK default.

    R2 and several card-free S3-compatible providers do not implement S3's
    full-object CRC-32 checksum type, which newer botocore versions attach to
    ``PutObject`` by default. Asking botocore for checksums only when an
    operation requires them keeps those uploads working without changing AWS
    S3 behavior (AWS keeps the SDK default).
    """
    provider = (getattr(settings, "storage_provider", "") or "").strip().lower()
    endpoint = (getattr(settings, "storage_endpoint_url", "") or "").strip().lower()
    custom_endpoint = bool(endpoint) and "amazonaws.com" not in endpoint
    if provider != "r2" and not custom_endpoint:
        return None
    from botocore.config import Config

    return Config(
        request_checksum_calculation="when_required",
        response_checksum_validation="when_required",
        # Custom S3-compatible endpoints (B2, Supabase, MinIO, R2) accept the
        # bucket in the path. AWS S3 keeps its SDK default because it never
        # reaches this branch.
        s3={"addressing_style": "path"},
    )


def _save_cloud(name: str, content: bytes, content_type: str) -> str:
    import boto3

    client = boto3.client(
        "s3",
        region_name=settings.storage_region,
        endpoint_url=settings.storage_endpoint_url or None,
        aws_access_key_id=settings.storage_access_key,
        aws_secret_access_key=settings.storage_secret_key,
        config=_cloud_client_config(),
    )
    key = "uploads/{}".format(name)
    client.put_object(
        Bucket=settings.storage_bucket,
        Key=key,
        Body=content,
        ContentType=content_type or "application/octet-stream",
    )
    return _build_cloud_url(key)


async def save_upload(file: UploadFile) -> str:
    """Validate and persist one uploaded image; return its public URL."""
    name = _new_name(file.filename or "")
    content = await _read_limited(file)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty."
        )
    _validate_image_content(name, content)

    # Production must never silently write uploads to the container filesystem.
    if settings.is_production and not settings.cloud_storage_enabled:
        logger.error("cloud_storage_not_configured_in_production")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cloud storage is not configured for production uploads.",
        )

    if settings.cloud_storage_enabled:
        try:
            return _save_cloud(name, content, _content_type_for_name(name))
        except Exception as exc:
            # Log only the exception class: boto3 errors may echo endpoint details.
            logger.warning("Cloud upload failed (%s).", type(exc).__name__)
            if settings.is_production:
                logger.error("cloud_upload_failed_in_production")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Cloud storage upload failed; refusing local fallback in production.",
                ) from exc

    return _save_local(name, content)


async def save_uploads(files: List[UploadFile], max_files: int = 4) -> List[str]:
    """Persist several uploads, enforcing the per-request file limit."""
    if len(files) > max_files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At most {} images may be uploaded at once.".format(max_files),
        )
    urls = []
    for file in files:
        urls.append(await save_upload(file))
    return urls
