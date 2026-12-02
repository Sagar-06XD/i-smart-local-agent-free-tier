"""
Adapter interface for a future BMC integration.

Only two built-in adapters exist:
* ``DisabledMunicipalAdapter`` — the default; performs no action.
* ``MockMunicipalAdapter`` — deterministic, in-memory, no network I/O.

A real BMC adapter must be supplied only after BMC provides an official API
specification, credentials and written authorization. No endpoint path, token
or department code is guessed here.
"""

import hashlib
from typing import Any, Callable, Dict, Protocol

from app.modules.municipal.schemas import (
    AdapterHealth,
    MunicipalStatusResult,
    MunicipalSubmission,
    MunicipalSubmissionResult,
)


class MunicipalAdapter(Protocol):
    """Stable interface for present and future municipal integrations."""

    name: str
    kind: str  # disabled | mock | official | unknown

    def is_ready(self) -> bool:
        """Return whether local configuration is sufficient for this adapter."""
        ...

    async def submit(self, submission: MunicipalSubmission) -> MunicipalSubmissionResult:
        """Submit one civic report and return the municipal reference ID."""
        ...

    async def get_status(self, external_reference_id: str) -> MunicipalStatusResult:
        """Read the current municipal status for a known reference ID."""
        ...

    async def close(self) -> None:
        """Release any adapter-owned resources."""
        ...


class DisabledMunicipalAdapter:
    name = "disabled"
    kind = "disabled"

    def is_ready(self) -> bool:
        return False

    async def submit(self, submission: MunicipalSubmission) -> MunicipalSubmissionResult:
        raise RuntimeError("Municipal integration is disabled.")

    async def get_status(self, external_reference_id: str) -> MunicipalStatusResult:
        raise RuntimeError("Municipal integration is disabled.")

    async def close(self) -> None:
        return None


class MockMunicipalAdapter:
    """Offline adapter for tests and demonstrations; never performs I/O."""

    name = "mock"
    kind = "mock"

    def is_ready(self) -> bool:
        return True

    @staticmethod
    def _reference(tracking_id: str) -> str:
        digest = hashlib.sha256(tracking_id.encode("utf-8")).hexdigest()[:10].upper()
        return "MOCK-BMC-" + digest

    async def submit(self, submission: MunicipalSubmission) -> MunicipalSubmissionResult:
        reference = self._reference(submission.tracking_id)
        return MunicipalSubmissionResult(
            external_reference_id=reference,
            status="submitted",
            raw_status="submitted",
        )

    async def get_status(self, external_reference_id: str) -> MunicipalStatusResult:
        return MunicipalStatusResult(
            external_reference_id=external_reference_id,
            status="in_progress",
            raw_status="in_progress",
        )

    async def close(self) -> None:
        return None


class UnknownMunicipalAdapter:
    """Returned for an unregistered adapter name; never allows transmission."""

    def __init__(self, name: str) -> None:
        self.name = name or "unknown"
        self.kind = "unknown"

    def is_ready(self) -> bool:
        return False

    async def submit(self, submission: MunicipalSubmission) -> MunicipalSubmissionResult:
        raise RuntimeError("Unknown municipal adapter; no request was sent.")

    async def get_status(self, external_reference_id: str) -> MunicipalStatusResult:
        raise RuntimeError("Unknown municipal adapter; no request was sent.")

    async def close(self) -> None:
        return None


AdapterFactory = Callable[[Any], MunicipalAdapter]
_OFFICIAL_ADAPTERS: Dict[str, AdapterFactory] = {}
_RESERVED_NAMES = {"disabled", "mock", "unknown"}


def register_official_adapter(name: str, factory: AdapterFactory) -> None:
    """Register an officially supplied adapter implementation.

    This registry is populated by code reviewed against the BMC API contract;
    it is never populated from an environment variable alone.
    """
    key = str(name or "").strip().lower()
    if not key or key in _RESERVED_NAMES:
        raise ValueError("Adapter name is reserved or empty.")
    _OFFICIAL_ADAPTERS[key] = factory


def official_adapter_names() -> tuple[str, ...]:
    return tuple(sorted(_OFFICIAL_ADAPTERS))


def build_adapter(runtime_settings: Any) -> MunicipalAdapter:
    """Select an adapter from settings without contacting any external service."""
    name = str(getattr(runtime_settings, "municipal_adapter", "disabled") or "disabled").strip().lower()
    if name == "disabled":
        return DisabledMunicipalAdapter()
    if name == "mock":
        return MockMunicipalAdapter()
    factory = _OFFICIAL_ADAPTERS.get(name)
    if factory is not None:
        return factory(runtime_settings)
    return UnknownMunicipalAdapter(name)


def adapter_is_official(adapter: MunicipalAdapter) -> bool:
    return getattr(adapter, "kind", "unknown") == "official"


def adapter_health(adapter: MunicipalAdapter) -> AdapterHealth:
    """Report local readiness without probing a government portal."""
    if getattr(adapter, "kind", "unknown") == "official" and adapter.is_ready():
        return AdapterHealth(ready=True, detail="Official adapter is configured.")
    return AdapterHealth(ready=False, detail="Official adapter is not configured or authorized.")
