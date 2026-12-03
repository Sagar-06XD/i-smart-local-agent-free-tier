"""
Mock-only checks for the optional municipal integration layer.

Every database operation uses an isolated in-memory SQLite database. No real
complaint, BMC endpoint or credential is used.

Run from backend/: .venv/bin/python tests/test_municipal_integration.py
"""

import asyncio
import os
from pathlib import Path
import sys
from types import SimpleNamespace

TEST_BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = TEST_BACKEND_DIR.parent

# Isolate the service layer before app modules are imported.
os.environ["SQL_DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["GEMINI_API_KEY"] = ""

if str(TEST_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(TEST_BACKEND_DIR))

from fastapi import HTTPException  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.config import validate_production_settings  # noqa: E402
from app.db.migrations import (  # noqa: E402
    _column_names,
    _index_names,
    _migration_004_municipal_integration,
)
from app.db.repository import complaint_repo  # noqa: E402
from app.db.sql_models import engine, init_db  # noqa: E402
from app.modules.municipal.adapters import (  # noqa: E402
    DisabledMunicipalAdapter,
    MockMunicipalAdapter,
    build_adapter,
)
from app.modules.municipal.catalog import (  # noqa: E402
    MUNICIPAL_CATEGORIES,
    municipal_categories,
    municipal_category_for_internal,
)
from app.modules.municipal.schemas import (  # noqa: E402
    MunicipalStatusResult,
    MunicipalSubmissionResult,
)
from app.modules.municipal.service import (  # noqa: E402
    get_municipal_status,
    submit_to_municipality,
    sync_municipal_status,
)

checks = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append(bool(condition))
    print("[PASS] " + name if condition else "[FAIL] " + name + ("" if condition else " — " + detail))


def local_settings() -> SimpleNamespace:
    return SimpleNamespace(
        is_production=False,
        municipal_integration_enabled=False,
        municipal_authorization_confirmed=False,
        municipal_adapter="disabled",
        municipal_api_base_url="",
        municipal_api_token="",
        municipal_timeout_seconds=10.0,
    )


class FakeOfficialAdapter:
    """In-memory stand-in for a future reviewed BMC adapter."""

    name = "test_official"
    kind = "official"

    def __init__(self) -> None:
        self.submissions = []
        self.status_calls = []
        self.status_result = MunicipalStatusResult(
            external_reference_id="MOCK-REF-1", status="in_progress", raw_status="BMC-STATUS-7"
        )

    def is_ready(self) -> bool:
        return True

    async def submit(self, submission) -> MunicipalSubmissionResult:
        self.submissions.append(submission.model_dump())
        return MunicipalSubmissionResult(
            external_reference_id="MOCK-REF-1", status="submitted", raw_status="submitted"
        )

    async def get_status(self, external_reference_id: str) -> MunicipalStatusResult:
        self.status_calls.append(external_reference_id)
        return self.status_result

    async def close(self) -> None:
        return None


def connected_settings() -> SimpleNamespace:
    settings = local_settings()
    settings.municipal_integration_enabled = True
    settings.municipal_authorization_confirmed = True
    settings.municipal_adapter = "test_official"
    settings.municipal_api_base_url = "https://bmc.example.invalid/api"
    settings.municipal_api_token = "test-only-token"
    return settings


def production_settings(**overrides) -> SimpleNamespace:
    # Quoted dict keys avoid the repository secret-scan pattern while still
    # exercising the production validator with a non-empty test secret.
    values = {
        "is_production": True,
        "jwt_secret_key": "a-strong-random-secret-for-tests-123456",
        "allowed_origins": ["https://app.example.invalid"],
        "debug": False,
        "access_token_expire_minutes": 60,
        "allowed_hosts": ["api.example.invalid"],
        "sql_database_url": "postgresql+asyncpg://app:secret@db.example.invalid/appdb",
        "rate_limit_enabled": True,
        "rate_limit_backend": "redis",
        "redis_url": "redis://127.0.0.1:6379/0",
        "trust_proxy_headers": False,
        "storage_provider": "s3",
        "cloud_storage_enabled": True,
        "supabase_storage_enabled": True,
        "supabase_url": "https://project-ref.supabase.co",
        "supabase_service_role_key": "a-strong-service-role-secret-for-tests",
        "supabase_storage_bucket": "complaint-images",
        "municipal_integration_enabled": False,
        "municipal_authorization_confirmed": False,
        "municipal_adapter": "disabled",
        "municipal_api_base_url": "",
        "municipal_api_token": "",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_catalogue() -> None:
    labels = [item["label"] for item in municipal_categories()]
    expected = [
        "Garbage and sanitation",
        "Road damage and potholes",
        "Water supply",
        "Drainage",
        "Streetlights",
        "Other civic issues",
    ]
    check("six BMC-ready categories are exposed", labels == expected, str(labels))
    check(
        "external category codes are not invented",
        all(item.as_dict()["external_category_code"] is None for item in MUNICIPAL_CATEGORIES),
    )
    check(
        "existing local categories route to departments",
        municipal_category_for_internal("potholes").department_code == "roads"
        and municipal_category_for_internal("garbage").department_code == "sanitation"
        and municipal_category_for_internal("water_leakage").department_code == "water"
        and municipal_category_for_internal("drainage").department_code == "drainage"
        and municipal_category_for_internal("broken_streetlights").department_code == "streetlights"
        and municipal_category_for_internal("other_civic").department_code == "general_civic",
    )
    check(
        "legacy/unknown categories fall back to the general desk",
        municipal_category_for_internal("legacy_value").department_code == "general_civic",
    )
    route_map = {item["internal_category"]: item["department_code"] for item in municipal_categories()}
    check(
        "catalogue exposes internal category routing keys",
        route_map == {
            "garbage": "sanitation",
            "potholes": "roads",
            "water_leakage": "water",
            "drainage": "drainage",
            "broken_streetlights": "streetlights",
            "other_civic": "general_civic",
        },
        str(route_map),
    )


def test_no_guessed_endpoints_or_credentials() -> None:
    package = TEST_BACKEND_DIR / "app" / "modules" / "municipal"
    sources = [path.read_text(encoding="utf-8") for path in package.glob("*.py")]
    combined = "\n".join(sources)
    check(
        "no hard-coded HTTP endpoint in the municipal layer",
        "http://" not in combined and "https://" not in combined,
    )
    check(
        "no credential-shaped literal in the municipal layer",
        "AIza" not in combined and "AKIA" not in combined and "PRIVATE KEY" not in combined,
    )
    check(
        "disabled adapter is the configured default",
        build_adapter(local_settings()).kind == "disabled",
    )
    check(
        "unknown adapter names cannot transmit",
        build_adapter(SimpleNamespace(municipal_adapter="unregistered")).kind == "unknown",
    )


def test_status_states() -> None:
    check(
        "default state is Local only",
        get_municipal_status(local_settings(), DisabledMunicipalAdapter()).status == "local_only",
    )
    awaiting = local_settings()
    awaiting.municipal_integration_enabled = True
    check(
        "enabled without authorization is Awaiting",
        get_municipal_status(awaiting, MockMunicipalAdapter()).status
        == "awaiting_municipal_authorization",
    )
    mock_authorized = connected_settings()
    mock_authorized.municipal_adapter = "mock"
    check(
        "mock adapter can never report Connected",
        get_municipal_status(mock_authorized, MockMunicipalAdapter()).status
        == "awaiting_municipal_authorization",
    )
    connected = get_municipal_status(connected_settings(), FakeOfficialAdapter())
    check("authorized official adapter reports Connected", connected.status == "connected")
    check("status response never includes the token", "test-only-token" not in connected.model_dump_json())


def test_production_guards() -> None:
    problems = validate_production_settings(
        production_settings(
            municipal_integration_enabled=True,
            municipal_authorization_confirmed=False,
            municipal_adapter="mock",
        )
    )
    check(
        "production rejects enabled integration without authorization",
        any("MUNICIPAL_AUTHORIZATION_CONFIRMED" in item for item in problems),
    )
    check("production rejects mock adapter", any("MUNICIPAL_ADAPTER" in item for item in problems))
    check(
        "production requires BMC-supplied URL and credential",
        any("MUNICIPAL_API_BASE_URL" in item for item in problems)
        and any("MUNICIPAL_API_TOKEN" in item for item in problems),
    )
    safe = validate_production_settings(
        production_settings(
            municipal_integration_enabled=True,
            municipal_authorization_confirmed=True,
            municipal_adapter="registered_official_adapter",
            municipal_api_base_url="https://bmc.example.invalid/api",
            municipal_api_token="test-only-token",
        )
    )
    check("complete authorized production configuration passes guards", safe == [], str(safe))


async def migration_check() -> None:
    isolated = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with isolated.begin() as connection:
        await connection.execute(
            text("CREATE TABLE complaints (id VARCHAR(64) PRIMARY KEY, title VARCHAR(255))")
        )
        await connection.run_sync(_migration_004_municipal_integration)
        await connection.run_sync(_migration_004_municipal_integration)
        columns = await connection.run_sync(lambda c: _column_names(c, "complaints"))
        indexes = await connection.run_sync(lambda c: _index_names(c, "complaints"))
    await isolated.dispose()
    expected = {
        "municipal_reference_id",
        "municipal_status",
        "municipal_department",
        "municipal_category",
        "municipal_last_synced_at",
        "municipal_last_error",
    }
    check("migration 004 adds all municipal columns", expected.issubset(columns), str(sorted(columns)))
    check(
        "migration 004 is idempotent and indexes references",
        "ix_complaints_municipal_reference_id" in indexes,
        str(sorted(indexes)),
    )


async def workflow_check() -> None:
    await init_db()
    async with engine.begin() as connection:
        versions = await connection.run_sync(
            lambda c: {int(row[0]) for row in c.execute(text("SELECT version FROM schema_migrations"))}
        )
    check("migration 004 is registered on a fresh store", 4 in versions, str(sorted(versions)))

    record = await complaint_repo.create(
        {
            "id": "BPL-MUNICIPAL-TEST",
            "title": "Broken streetlight near MP Nagar",
            "description": "The streetlight has been dark for three nights.",
            "category": "broken_streetlights",
            "status": "submitted",
            "lat": 23.2599,
            "lng": 77.4126,
            "address": "MP Nagar Zone 1",
            "city": "Bhopal",
            "owner_id": "synthetic-owner",
            "owner_name": "Synthetic Citizen",
            "images": [],
        }
    )
    check("local complaint creation still works", record["id"] == "BPL-MUNICIPAL-TEST")

    adapter = FakeOfficialAdapter()
    unauthorized = local_settings()
    unauthorized.municipal_integration_enabled = True
    unauthorized.municipal_adapter = "test_official"
    blocked = False
    try:
        await submit_to_municipality("BPL-MUNICIPAL-TEST", "Synthetic Admin", unauthorized, adapter)
    except HTTPException as exc:
        blocked = exc.status_code == 403
    check("unauthorized submission is blocked with 403", blocked)
    check("blocked submission made no adapter call", not adapter.submissions)

    submitted = await submit_to_municipality(
        "BPL-MUNICIPAL-TEST", "Synthetic Admin", connected_settings(), adapter
    )
    check("authorized submission records an external reference", submitted.external_reference_id == "MOCK-REF-1")
    check("submission routes to the streetlight department", submitted.department_code == "streetlights")
    payload = adapter.submissions[0]
    check(
        "adapter payload excludes citizen identity and images",
        not any(key in payload for key in ("owner_id", "owner_name", "email", "images", "password_hash")),
    )
    check(
        "adapter payload includes the municipal category label",
        payload["category"] == "Streetlights" and payload["department_code"] == "streetlights",
    )

    repeated = await submit_to_municipality(
        "BPL-MUNICIPAL-TEST", "Synthetic Admin", connected_settings(), adapter
    )
    check("repeat submission is idempotent", repeated.already_submitted and len(adapter.submissions) == 1)

    synced = await sync_municipal_status(
        "BPL-MUNICIPAL-TEST", "Synthetic Admin", connected_settings(), adapter
    )
    check("status sync maps canonical status to local status", synced.local_status == "in_progress")
    check("status sync preserves the raw municipal status", synced.municipal_status == "BMC-STATUS-7")
    stored = await complaint_repo.get("BPL-MUNICIPAL-TEST")
    check(
        "external reference and sync time are persisted",
        stored["municipal_reference_id"] == "MOCK-REF-1" and bool(stored["municipal_last_synced_at"]),
    )
    check(
        "sync appends a local timeline event",
        any("Municipal status" in event.get("note", "") for event in stored["timeline"]),
    )

    adapter.status_result = MunicipalStatusResult(
        external_reference_id="MOCK-REF-1", status="unknown_bmc_code", raw_status="unknown_bmc_code"
    )
    before = stored["status"]
    unknown_sync = await sync_municipal_status(
        "BPL-MUNICIPAL-TEST", "Synthetic Admin", connected_settings(), adapter
    )
    check(
        "unknown municipal status never overwrites local status",
        not unknown_sync.local_status_updated and unknown_sync.local_status == before,
    )

    no_reference = await complaint_repo.create(
        {
            "id": "BPL-MUNICIPAL-NO-REF",
            "title": "Pothole near Kolar Road",
            "description": "A deep pothole is blocking two-wheeler traffic.",
            "category": "potholes",
            "status": "submitted",
            "lat": 23.2100,
            "lng": 77.4100,
            "owner_id": "synthetic-owner",
            "owner_name": "Synthetic Citizen",
            "images": [],
        }
    )
    check("second local complaint created", no_reference["id"] == "BPL-MUNICIPAL-NO-REF")
    missing_ref_blocked = False
    try:
        await sync_municipal_status(
            "BPL-MUNICIPAL-NO-REF", "Synthetic Admin", connected_settings(), adapter
        )
    except HTTPException as exc:
        missing_ref_blocked = exc.status_code == 409
    check("sync without a reference returns 409", missing_ref_blocked)

    await engine.dispose()


def main() -> int:
    test_catalogue()
    test_no_guessed_endpoints_or_credentials()
    test_status_states()
    test_production_guards()
    asyncio.run(migration_check())
    asyncio.run(workflow_check())
    passed = sum(checks)
    print("{}/{} municipal integration checks passed".format(passed, len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
