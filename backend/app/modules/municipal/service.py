"""
Municipal submission and status-synchronisation orchestration.

All outbound actions are gated by an explicit authorization flag AND an
officially registered adapter. By default complaints stay entirely local.
"""

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import HTTPException, status as http_status

from app.core.config import settings
from app.core.enums import STATUSES
from app.db.repository import complaint_repo
from app.modules.complaints.service import get_complaint
from app.modules.municipal.adapters import (
    adapter_is_official,
    build_adapter,
    official_adapter_names,
)
from app.modules.municipal.catalog import municipal_category_for_internal
from app.modules.municipal.schemas import (
    MunicipalStatusOut,
    MunicipalSubmitOut,
    MunicipalSubmission,
    MunicipalSyncOut,
)

_active_adapter: Optional[Any] = None

_STATUS_LABELS = {
    "local_only": "Local only",
    "awaiting_municipal_authorization": "Awaiting municipal authorization",
    "connected": "Connected",
}

_STATUS_DESCRIPTIONS = {
    "local_only": "Complaints remain in this application only; no external municipal request is made.",
    "awaiting_municipal_authorization": (
        "Municipal authorization or an official adapter is not configured; complaints remain local only."
    ),
    "connected": (
        "An authorized official adapter is configured. This indicator reflects local configuration, "
        "not a claimed government partnership."
    ),
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def get_municipal_adapter(runtime_settings: Any = settings) -> Any:
    """Return the lazily built adapter singleton for normal application use."""
    global _active_adapter
    if _active_adapter is None:
        _active_adapter = build_adapter(runtime_settings)
    return _active_adapter


def reset_municipal_adapter() -> None:
    """Clear the cached adapter (used by isolated tests and restarts)."""
    global _active_adapter
    _active_adapter = None


async def close_municipal_adapter() -> None:
    """Release adapter-owned resources on application shutdown."""
    global _active_adapter
    if _active_adapter is not None:
        closer = getattr(_active_adapter, "close", None)
        if callable(closer):
            await closer()
        _active_adapter = None


def get_municipal_status(runtime_settings: Any = settings, adapter: Any = None) -> MunicipalStatusOut:
    """Compute the safe integration indicator without contacting any portal."""
    active = adapter if adapter is not None else get_municipal_adapter(runtime_settings)
    enabled = bool(getattr(runtime_settings, "municipal_integration_enabled", False))
    authorized = bool(getattr(runtime_settings, "municipal_authorization_confirmed", False))

    if not enabled:
        status_value = "local_only"
    elif (
        authorized
        and adapter_is_official(active)
        and bool(getattr(active, "is_ready", lambda: False)())
    ):
        status_value = "connected"
    else:
        status_value = "awaiting_municipal_authorization"

    return MunicipalStatusOut(
        status=status_value,  # type: ignore[arg-type]
        label=_STATUS_LABELS[status_value],
        description=_STATUS_DESCRIPTIONS[status_value],
        enabled=enabled,
        authorization_confirmed=authorized,
        adapter=str(getattr(active, "name", "unknown")),
        official_adapter_available=bool(official_adapter_names()) or adapter_is_official(active),
    )


def _require_connected(
    runtime_settings: Any,
    adapter: Any,
) -> None:
    state = get_municipal_status(runtime_settings, adapter)
    if state.status != "connected":
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail=(
                "Municipal transmission is not authorized. Status is '{}'; "
                "complaints remain local only.".format(state.status)
            ),
        )


def _submission_from_complaint(complaint: dict[str, Any]) -> tuple[MunicipalSubmission, Any]:
    category = municipal_category_for_internal(complaint.get("category"))
    submission = MunicipalSubmission(
        tracking_id=str(complaint["id"]),
        title=str(complaint.get("title") or ""),
        description=str(complaint.get("description") or ""),
        category=category.label,
        department_code=category.department_code,
        department_label=category.department_label,
        lat=float(complaint.get("lat", 0.0)),
        lng=float(complaint.get("lng", 0.0)),
        address=complaint.get("address"),
        city=str(complaint.get("city") or "Bhopal"),
        status=str(complaint.get("status") or "submitted"),
        created_at=str(complaint.get("created_at") or _now_iso()),
    )
    return submission, category


def _safe_error(exc: BaseException) -> str:
    """Return only the exception class name; adapter errors may contain URLs."""
    return type(exc).__name__[:255]


async def submit_to_municipality(
    complaint_id: str,
    actor_name: str,
    runtime_settings: Any = settings,
    adapter: Any = None,
) -> MunicipalSubmitOut:
    """Submit a local complaint through an authorized official adapter."""
    active = adapter if adapter is not None else get_municipal_adapter(runtime_settings)
    _require_connected(runtime_settings, active)

    complaint = await get_complaint(complaint_id)
    existing_reference = complaint.get("municipal_reference_id")
    if existing_reference:
        return MunicipalSubmitOut(
            tracking_id=str(complaint["id"]),
            external_reference_id=str(existing_reference),
            municipal_status=complaint.get("municipal_status"),
            department_code=complaint.get("municipal_department"),
            already_submitted=True,
        )

    submission, category = _submission_from_complaint(complaint)
    try:
        result = await active.submit(submission)
    except Exception as exc:
        await complaint_repo.update(
            str(complaint["id"]), {"municipal_last_error": _safe_error(exc)}
        )
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="Municipal submission failed; the local complaint was not changed.",
        ) from None

    reference = str(result.external_reference_id or "").strip()
    if not reference:
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="Municipal adapter returned no reference ID; nothing was recorded.",
        )

    raw_status = str(result.raw_status or result.status)
    patch = {
        "municipal_reference_id": reference,
        "municipal_status": raw_status,
        "municipal_department": category.department_label,
        "municipal_category": category.label,
        "municipal_last_synced_at": _now_iso(),
        "municipal_last_error": None,
    }
    await complaint_repo.update(str(complaint["id"]), patch)
    await complaint_repo.append_timeline(
        str(complaint["id"]),
        {
            "status": str(complaint.get("status") or "submitted"),
            "note": "Municipal reference {} recorded for {}.".format(reference, category.department_label),
            "at": _now_iso(),
            "by": actor_name,
        },
    )
    return MunicipalSubmitOut(
        tracking_id=str(complaint["id"]),
        external_reference_id=reference,
        municipal_status=raw_status,
        department_code=category.department_code,
        already_submitted=False,
    )


async def sync_municipal_status(
    complaint_id: str,
    actor_name: str,
    runtime_settings: Any = settings,
    adapter: Any = None,
) -> MunicipalSyncOut:
    """Synchronise a known municipal status back into the local complaint."""
    active = adapter if adapter is not None else get_municipal_adapter(runtime_settings)
    _require_connected(runtime_settings, active)

    complaint = await get_complaint(complaint_id)
    reference = str(complaint.get("municipal_reference_id") or "").strip()
    if not reference:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="This complaint has no municipal reference ID to synchronise.",
        )

    try:
        result = await active.get_status(reference)
    except Exception as exc:
        await complaint_repo.update(
            str(complaint["id"]), {"municipal_last_error": _safe_error(exc)}
        )
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="Municipal status synchronisation failed; local status was not changed.",
        ) from None

    raw_status = str(result.raw_status or result.status)
    mapped_status = str(result.status)
    current_status = str(complaint.get("status") or "submitted")
    local_status_updated = mapped_status in STATUSES and mapped_status != current_status

    patch: dict[str, Any] = {
        "municipal_status": raw_status,
        "municipal_last_synced_at": _now_iso(),
        "municipal_last_error": None,
    }
    if local_status_updated:
        patch["status"] = mapped_status

    await complaint_repo.update(str(complaint["id"]), patch)
    note = "Municipal status '{}' recorded.".format(raw_status)
    if local_status_updated:
        note += " Local status updated to '{}'.".format(mapped_status)
    await complaint_repo.append_timeline(
        str(complaint["id"]),
        {
            "status": patch.get("status", current_status),
            "note": note,
            "at": _now_iso(),
            "by": actor_name,
        },
    )

    return MunicipalSyncOut(
        tracking_id=str(complaint["id"]),
        external_reference_id=reference,
        municipal_status=raw_status,
        local_status=str(patch.get("status", current_status)),
        local_status_updated=local_status_updated,
        synced_at=str(patch["municipal_last_synced_at"]),
    )
