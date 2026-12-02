# Bhopal Municipal Corporation integration readiness

Last reviewed: 2026-11-30. **No deployment was performed. No official API access, credentials, partnership or authorization has been obtained or claimed.**

This document describes an opt-in integration layer prepared inside the existing application. Local complaint registration, local tracking, SQLite storage and the current UI continue to work exactly as before.

## 1. What is implemented

- `backend/app/modules/municipal/catalog.py` — six citizen-facing categories and internal department routing buckets.
- `backend/app/modules/municipal/adapters.py` — an adapter interface, a disabled default, an offline mock, and a registry for a future officially supplied adapter.
- `backend/app/modules/municipal/service.py` — authorization gate, submission, external reference recording and status synchronisation.
- `backend/app/modules/municipal/router.py` — additive `/api/municipal/*` routes.
- Migration `004` — six nullable columns on `complaints`, plus an index on the municipal reference ID. Existing rows are not modified or deleted.
- Frontend status badge on the Report and Admin pages, driven by the public `/api/municipal/status` endpoint.

No government portal is scraped. No HTTP request is made to any municipal system by the built-in code. No endpoint path or credential is guessed.

## 2. Integration status indicator

`GET /api/municipal/status` returns one of:

| Status | Meaning | Outbound municipal requests |
|---|---|---|
| `local_only` | Integration disabled (default). | Never |
| `awaiting_municipal_authorization` | Integration enabled, but authorization, an official adapter or adapter credentials are missing. | Never |
| `connected` | Authorization confirmed and a reviewed official adapter reports local readiness. | Only through that adapter |

`connected` means only that an officially supplied adapter is configured in this deployment. It is **not** a government partnership claim. Actual connectivity and SLA verification must be performed against BMC's approved test environment by the adapter implementation.

The same status is included as `municipal_integration` in `/api/health` for operators.

## 3. Supported categories and routing

These are internal routing buckets, not claimed BMC department names or codes.

| Citizen-facing category | Local category value | Internal department route |
|---|---|---|
| Garbage and sanitation | `garbage` | `sanitation` |
| Road damage and potholes | `potholes` | `roads` |
| Water supply | `water_leakage` | `water` |
| Drainage | `drainage` | `drainage` |
| Streetlights | `broken_streetlights` | `streetlights` |
| Other civic issues | `other_civic` | `general_civic` |

The public catalogue response includes `internal_category`, so a client can map a stored local category to its internal department route without duplicating the table. `external_category_code` is deliberately `None` in the catalogue. BMC must supply the official category/ward taxonomy before it is filled. An adapter must translate BMC-specific values into these neutral values; unknown local values fall back to `general_civic` without changing the stored complaint.

## 4. New complaint fields (additive only)

Migration `004` adds nullable columns:

- `municipal_reference_id`
- `municipal_status`
- `municipal_department`
- `municipal_category`
- `municipal_last_synced_at`
- `municipal_last_error`

These fields also appear in complaint JSON responses. Existing records keep `null` values and remain fully usable.

## 5. API routes

| Route | Access | Purpose |
|---|---|---|
| `GET /api/municipal/status` | Public | Safe integration indicator; no secrets |
| `GET /api/municipal/categories` | Public | Category catalogue and internal routing |
| `POST /api/municipal/complaints/{id}/submit` | Admin | Submit through an authorized official adapter; idempotent when a reference already exists |
| `POST /api/municipal/complaints/{id}/sync` | Admin | Read status for a stored reference and mirror it into local tracking |

Submission and synchronisation return HTTP `403` unless the status is `connected`. A missing reference returns HTTP `409`. Adapter failures return HTTP `502` and record only the exception class name in `municipal_last_error`; URLs, tokens and payloads are never stored there.

Data minimisation: the adapter receives tracking ID, title, description, category, department, coordinates, address, city, status and creation time. It does **not** receive the citizen's name, email, phone, password hash, uploaded images or local JWT.

## 6. What BMC must provide before integration can be enabled

Written authorization and a technical contract from Bhopal Municipal Corporation are required. Until every item below is available, the deployment must remain `local_only` or `awaiting_municipal_authorization`.

### Authorization and governance

1. Written approval to submit civic complaints on behalf of the application, including the authorized signatory and scope.
2. Confirmation that citizen complaint data may be transmitted, including the lawful basis, retention period and redaction rules.
3. Named production, staging/sandbox and test environments, plus a designated technical contact and escalation path.
4. An agreed go-live date, rate limits, SLA and incident-reporting process.
5. Explicit approval of the department routing table and category mapping above, or BMC's official replacement taxonomy.

### API access and permissions

1. The official API specification (OpenAPI/Swagger or equivalent) with exact method, path, request schema and response schema for:
   - creating/submitting one complaint;
   - reading the status of one complaint by its municipal reference ID;
   - optional webhook/callback delivery and replay behaviour, if BMC supports it.
2. A sandbox base URL and a production base URL supplied by BMC. This application has **no default URL**.
3. Authentication mechanism and credentials issued by BMC, such as OAuth client credentials, API key, mTLS certificate or signed request scheme. This application has **no default credential**.
4. Least-privilege scopes: permission to create a complaint and read complaint status only. No admin, user-management, bulk-export or portal-scraping permission is needed.
5. IP allowlisting details for the deployment's egress addresses, including certificate pinning requirements if applicable.
6. Official status vocabulary and allowed transitions, so the adapter can normalise BMC statuses into `submitted`, `under_review`, `verified`, `in_progress`, `resolved` and `rejected`.
7. Official department, ward and category codes, including how Bhopal ward names from this app map to BMC identifiers.
8. Reference ID format, idempotency key behaviour and duplicate-submission policy.
9. Error codes, retry guidance and timeout expectations.

### Operational verification

1. A BMC-provided test dataset and test credentials.
2. A jointly executed sandbox test plan covering submission, duplicate submission, status read, status update, webhook replay and failure handling.
3. Evidence that only authorized personnel can enable `MUNICIPAL_AUTHORIZATION_CONFIRMED`.
4. A rollback decision recorded before go-live.

## 7. Configuration and deployment sequence

Configuration lives in protected environment variables or the gitignored `backend/.env`:

```text
MUNICIPAL_INTEGRATION_ENABLED=false
MUNICIPAL_AUTHORIZATION_CONFIRMED=false
MUNICIPAL_ADAPTER=disabled
MUNICIPAL_API_BASE_URL=""
MUNICIPAL_API_TOKEN=""
MUNICIPAL_TIMEOUT_SECONDS=10
```

Sequence:

1. Keep the defaults above during development and testing.
2. After BMC provides the contract, implement an adapter against `MunicipalAdapter` and register it with `register_official_adapter()`. Review that code like any external integration.
3. Fill `MUNICIPAL_API_BASE_URL` and the adapter-approved credential from BMC. Never commit these values.
4. Configure production guards (`ALLOWED_HOSTS`, HTTPS origins, Redis, etc.) as described in `docs/PRODUCTION_READINESS.md`.
5. Set `MUNICIPAL_ADAPTER` to the registered adapter name and `MUNICIPAL_INTEGRATION_ENABLED=true` only after written authorization.
6. Set `MUNICIPAL_AUTHORIZATION_CONFIRMED=true` only in the authorized deployment. Production startup rejects a mismatch between these flags and an incomplete adapter configuration.
7. Validate in BMC's sandbox with synthetic test complaints only.
8. Go live only after the governance checklist above is signed off.

Rollback: set `MUNICIPAL_INTEGRATION_ENABLED=false`. All local data and reference IDs remain; no future BMC request is made.

## 8. Tests

`backend/tests/test_municipal_integration.py` is a mock-only suite:

- verifies the six categories and routing table;
- verifies no built-in endpoint URL or credential is present;
- verifies the three status states, including the `403` gate before authorization;
- verifies mock submission creates a deterministic external reference without network I/O;
- verifies status sync maps a canonical status, preserves unknown raw statuses and appends timeline events;
- verifies migration `004` adds columns idempotently to an older complaints table;
- verifies production guards reject an enabled-but-unauthorized or mock-only configuration.

Run it with:

```bash
bash backend/tests/run_checks.sh
```
