"""Validated complaint-image storage.

Production uses Supabase Storage through its Storage REST API. The legacy
S3-compatible backend and the local filesystem remain available for existing
deployments and local development, but production startup validation now
requires Supabase Storage.

Secrets are read only from ``app.core.config.settings``. No URL, key, token or
object path is logged; error logs contain only the exception class name.
"""

import logging
import posixpath
import uuid
from pathlib import Path
from typing import List
from urllib.parse import quote, unquote, urlparse

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

logger = logging.getLogger(__name__)

_CHUNK_SIZE = 64 * 1024
_SUPABASE_TIMEOUT_SECONDS = 15.0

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


def _delete_local(key: str) -> bool:
    root = settings.upload_dir.resolve()
    target = (settings.upload_dir / key).resolve()
    if target != root and root not in target.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image reference.",
        )
    if target.is_file():
        target.unlink()
        return True
    return False


# ---------------------------------------------------------------------------
# Supabase Storage (production)
# ---------------------------------------------------------------------------


def _supabase_storage_base() -> str:
    return "{}/storage/v1".format(settings.supabase_url.rstrip("/"))


def _supabase_bucket_path() -> str:
    return quote(settings.supabase_storage_bucket, safe="")


def _supabase_object_url(key: str) -> str:
    return "{}/object/{}/{}".format(
        _supabase_storage_base(),
        _supabase_bucket_path(),
        quote(key.lstrip("/"), safe="/"),
    )


def _supabase_public_url(key: str) -> str:
    return "{}/object/public/{}/{}".format(
        _supabase_storage_base(),
        _supabase_bucket_path(),
        quote(key.lstrip("/"), safe="/"),
    )


def _supabase_headers(content_type: str = "", upsert: bool = False) -> dict:
    key = settings.supabase_storage_key
    headers = {
        "apikey": key,
        "Authorization": "Bearer {}".format(key),
    }
    if content_type:
        headers["Content-Type"] = content_type
    if upsert:
        headers["x-upsert"] = "true"
    return headers


async def _supabase_request(method: str, url: str, **kwargs):
    """Issue one Supabase Storage request.

    Imported lazily so the module remains importable when the optional HTTP
    dependency is not installed in a minimal development environment. Tests
    patch this function instead of making network calls.
    """
    import httpx

    async with httpx.AsyncClient(timeout=_SUPABASE_TIMEOUT_SECONDS) as client:
        return await client.request(method, url, **kwargs)


async def _save_supabase(name: str, content: bytes, content_type: str) -> str:
    key = "uploads/{}".format(name)
    response = await _supabase_request(
        "POST",
        _supabase_object_url(key),
        content=content,
        headers=_supabase_headers(content_type=content_type),
    )
    response.raise_for_status()
    if settings.supabase_storage_public:
        return _supabase_public_url(key)
    return await _supabase_signed_url(key)


async def _supabase_signed_url(key: str) -> str:
    url = "{}/object/sign/{}/{}".format(
        _supabase_storage_base(),
        _supabase_bucket_path(),
        quote(key.lstrip("/"), safe="/"),
    )
    response = await _supabase_request(
        "POST",
        url,
        json={"expiresIn": settings.supabase_signed_url_ttl_seconds},
        headers=_supabase_headers(),
    )
    response.raise_for_status()
    payload = response.json()
    signed = payload.get("signedURL") or payload.get("signedUrl") or ""
    if not signed:
        raise RuntimeError("Supabase did not return a signed URL")

    base = settings.supabase_url.rstrip("/")
    if signed.startswith("http://") or signed.startswith("https://"):
        return signed
    if signed.startswith("/storage/v1/"):
        return base + signed
    if signed.startswith("/"):
        return "{}/storage/v1{}".format(base, signed)
    return "{}/storage/v1/{}".format(base, signed)


async def _delete_supabase(key: str) -> bool:
    response = await _supabase_request(
        "DELETE",
        _supabase_object_url(key),
        headers=_supabase_headers(),
    )
    response.raise_for_status()
    return True


def _storage_key(reference: str) -> str:
    """Resolve a stored public/signed URL or a bare object key to a safe key.

    Rejects foreign projects, foreign buckets and traversal segments so a caller
    cannot turn a deletion request into an arbitrary object operation.
    """
    value = (reference or "").strip()
    if not value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An image reference is required.",
        )

    if "://" in value:
        parsed = urlparse(value)
        expected = urlparse(settings.supabase_url)
        if parsed.scheme != expected.scheme or parsed.netloc != expected.netloc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Image reference does not belong to the configured storage project.",
            )
        marker = "/storage/v1/object/"
        index = parsed.path.find(marker)
        if index < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported image reference.",
            )
        remainder = parsed.path[index + len(marker) :]
        parts = remainder.split("/", 2)
        if len(parts) != 3 or parts[0] not in ("public", "sign", "authenticated"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported image reference.",
            )
        bucket, encoded_key = parts[1], parts[2]
        if bucket != settings.supabase_storage_bucket:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Image reference belongs to a different bucket.",
            )
        key = unquote(encoded_key)
    else:
        key = value.lstrip("/")

    if any(part == ".." for part in key.split("/")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image reference.",
        )
    normalized = posixpath.normpath(key)
    if not normalized or normalized in (".", "..") or normalized.startswith("../"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image reference.",
        )
    return normalized


async def get_upload_url(reference: str) -> str:
    """Return a usable URL for a stored image.

    Public buckets get a stable public URL. Private buckets get a signed,
    expiring URL generated with the server-side key.
    """
    key = _storage_key(reference)
    if settings.supabase_storage_enabled:
        try:
            if settings.supabase_storage_public:
                return _supabase_public_url(key)
            return await _supabase_signed_url(key)
        except Exception as exc:
            logger.warning(
                "supabase_storage_url_failed (%s)", type(exc).__name__
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Image storage is temporarily unavailable.",
            ) from exc
    if settings.cloud_storage_enabled:
        return _build_cloud_url(key)
    return "/uploads/{}".format(key)


async def delete_upload(reference: str) -> bool:
    """Delete one stored complaint image by URL or object key."""
    key = _storage_key(reference)
    if not key.startswith("uploads/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only complaint images under uploads/ may be deleted.",
        )

    if settings.supabase_storage_enabled:
        try:
            return await _delete_supabase(key)
        except Exception as exc:
            logger.warning(
                "supabase_storage_delete_failed (%s)", type(exc).__name__
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Image storage deletion failed.",
            ) from exc

    if settings.cloud_storage_enabled:
        try:
            return _delete_cloud(key)
        except Exception as exc:
            logger.warning("cloud_storage_delete_failed (%s)", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Image storage deletion failed.",
            ) from exc

    if settings.is_production:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Image storage is not configured for production deletions.",
        )
    return _delete_local(key)


async def delete_uploads(references: List[str]) -> int:
    """Delete several images, returning how many were removed."""
    deleted = 0
    for reference in references:
        if await delete_upload(reference):
            deleted += 1
    return deleted


# ---------------------------------------------------------------------------
# Legacy S3-compatible storage (development / backward compatibility)
# ---------------------------------------------------------------------------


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

    R2 and several S3-compatible providers do not implement S3's full-object
    CRC-32 checksum type, which newer botocore versions attach to ``PutObject``
    by default. Asking botocore for checksums only when an operation requires
    them keeps those uploads working without changing AWS S3 behavior.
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
        # Custom S3-compatible endpoints accept the bucket in the path. AWS S3
        # keeps its SDK default because it never reaches this branch.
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


def _delete_cloud(key: str) -> bool:
    import boto3

    client = boto3.client(
        "s3",
        region_name=settings.storage_region,
        endpoint_url=settings.storage_endpoint_url or None,
        aws_access_key_id=settings.storage_access_key,
        aws_secret_access_key=settings.storage_secret_key,
        config=_cloud_client_config(),
    )
    client.delete_object(Bucket=settings.storage_bucket, Key=key)
    return True


# ---------------------------------------------------------------------------
# Public API used by the storage and complaints routers
# ---------------------------------------------------------------------------


async def save_upload(file: UploadFile) -> str:
    """Validate and persist one uploaded image; return its public URL."""
    name = _new_name(file.filename or "")
    content = await _read_limited(file)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty."
        )
    _validate_image_content(name, content)

    if settings.supabase_storage_enabled:
        try:
            return await _save_supabase(name, content, _content_type_for_name(name))
        except Exception as exc:
            logger.warning(
                "supabase_storage_upload_failed (%s)", type(exc).__name__
            )
            if settings.is_production:
                logger.error("supabase_storage_upload_failed_in_production")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=(
                        "Image storage upload failed; refusing local fallback "
                        "in production."
                    ),
                ) from exc

    elif settings.cloud_storage_enabled:
        try:
            return _save_cloud(name, content, _content_type_for_name(name))
        except Exception as exc:
            # Log only the exception class: provider errors may echo endpoints.
            logger.warning("cloud_upload_failed (%s)", type(exc).__name__)
            if settings.is_production:
                logger.error("cloud_upload_failed_in_production")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=(
                        "Cloud storage upload failed; refusing local fallback "
                        "in production."
                    ),
                ) from exc

    elif settings.is_production:
        logger.error("image_storage_not_configured_in_production")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Image storage is not configured for production uploads.",
        )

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
