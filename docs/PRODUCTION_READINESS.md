# Production readiness notes

Last reviewed: 2026-11-30. No deployment was performed.

## Supported Python runtime

**Python 3.11+ is the minimum supported version for deployment.** It was validated on CPython 3.11.18
in a clean virtualenv: the full requirement set installed, `pip check` was clean, the complete test
suite passed, and `pip-audit` reported no known vulnerabilities.

Install exactly:

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt -c constraints-python3.11.txt
```

`backend/constraints-python3.11.txt` is the tested, exact version set. `asyncpg` and `redis` are
default dependencies. `sentence-transformers` is optional and lives in `backend/requirements-ai.txt`
so the default install never pulls PyTorch/CUDA; enable it only on a host with enough memory:
`.venv/bin/pip install -r requirements-ai.txt -c constraints-python3.11.txt`. The constraints file
only constrains versions and does not install the optional AI pins by itself.

Python 3.9 is EOL and **unsupported for deployment**. The historical `constraints-python3.9.txt`
has 42 known advisories in 7 packages and the fixed releases require Python >=3.10 or >=3.11. Keep the
existing 3.9.6 venv only as a local reference; do not promote it to production.

## Recommended production database

Use **managed PostgreSQL** for the SQL store. The existing async SQLAlchemy layer already accepts
`postgresql+asyncpg://...`; plain `postgresql://` and `postgres://` URLs are normalised automatically in
`backend/app/core/config.py`. libpq-only URL parameters are also normalised for asyncpg: `sslmode` becomes
`ssl`, and `channel_binding` is dropped. Keep SQLite as the local default; it continues to work unchanged
when `SQL_DATABASE_URL` is not overridden.

MongoDB remains optional and is only needed if you want the geospatial complaint store. It is not
required for authentication, complaints, admin, GIS GeoJSON, or the current SQLite workflow. If you do
enable it in production, use a managed replica set with authentication, TLS and backups.

## Production environment checklist

Set these in the deployment environment (or a protected `.env`), never in tracked files:

| Variable | Production requirement |
|---|---|
| `APP_ENV` | `production` (activates strict guards) |
| `DEBUG` | `false` |
| `JWT_SECRET_KEY` | Real random secret, at least 32 characters |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | At most 1440 |
| `ALLOWED_ORIGINS` | Comma-separated trusted **HTTPS** origins only |
| `ALLOWED_HOSTS` | Comma-separated trusted host names; required in production |
| `SQL_DATABASE_URL` | Managed PostgreSQL async URL |
| `RATE_LIMIT_ENABLED` | `true` |
| `RATE_LIMIT_BACKEND` | `redis` (or `auto` with `REDIS_URL` set); selecting `memory` directly is rejected |
| `REDIS_URL` | Managed Redis/Valkey URL for shared rate limits |
| `TRUST_PROXY_HEADERS` | Enable only behind a trusted proxy/load balancer |
| `AUTH_RATE_LIMIT_PER_MINUTE` / `CHAT_RATE_LIMIT_PER_MINUTE` / `UPLOAD_RATE_LIMIT_PER_MINUTE` | Tune to traffic; defaults are conservative |
| `ADMIN_EMAILS` | Local bootstrap only; production registration always creates citizens |
| `SEED_DEMO_DATA` | `false` so synthetic demo rows are not added to live data |
| `RUN_DB_MIGRATIONS_ON_STARTUP` | `false` in production; migrations run as a separate one-off step before workers |
| `SUPABASE_URL` | Real Supabase project URL (`https://<project-ref>.supabase.co`). Required in production. |
| `SUPABASE_SERVICE_ROLE_KEY` | Server-side secret used for Storage uploads and deletes. Never expose it to the frontend. The anon key alone is not sufficient unless the bucket has unsafe public write policies. |
| `SUPABASE_STORAGE_BUCKET` | Bucket name, default `complaint-images`. Create it once with public read when `SUPABASE_STORAGE_PUBLIC=true`. |
| `SUPABASE_STORAGE_PUBLIC` | `true` returns stable public object URLs; `false` returns signed, expiring URLs (TTL set by `SUPABASE_STORAGE_SIGNED_URL_TTL_SECONDS`). |
| `CLOUD_STORAGE_*` | Legacy S3/R2/MinIO settings retained for development only. Production validation requires Supabase Storage and no longer requires these credentials. |
| `MUNICIPAL_INTEGRATION_ENABLED` | `false` until written BMC authorization and an official adapter exist |
| `MUNICIPAL_AUTHORIZATION_CONFIRMED` | `true` only in the authorized deployment; never a substitute for written approval |
| `MUNICIPAL_ADAPTER` | Registered official adapter name; `disabled`/`mock` are rejected in production |
| `MUNICIPAL_API_BASE_URL` / `MUNICIPAL_API_TOKEN` | Supplied only by BMC; no default endpoint or credential is guessed |
| `GEMINI_API_KEY` | Real key only in the protected environment |

`backend/.env` is gitignored and intentionally skipped by the secret scanner. `.env.example` contains
placeholders only.

## Shared rate limiting

`backend/app/core/ratelimit.py` provides:

- an atomic Redis sorted-set sliding window using a Lua script, safe for multiple workers and instances;
- a bounded in-process fallback (at most 4096 client/bucket keys and 100 requests per key per minute)
  when Redis is unavailable;
- degraded readiness reporting (`status=degraded`, `rate_limit_mode=memory_fallback`) while the
  process enforces limits locally. The fallback is not shared across workers or instances and remains
  active until the process restarts;
- client keys from the direct peer address unless `TRUST_PROXY_HEADERS` is explicitly enabled.

Production startup validation rejects `RATE_LIMIT_BACKEND=memory`, a missing `REDIS_URL`, or a missing
`ALLOWED_HOSTS`.

## Municipal integration guardrails

The BMC integration layer is opt-in and local-only by default. Production startup rejects an enabled integration without a confirmed authorization flag, an official registered adapter, a BMC-supplied base URL and adapter credentials. Mock and disabled adapters can never produce `connected` status. See `docs/MUNICIPAL_INTEGRATION.md` for the exact BMC access and permissions still required; no partnership is claimed.

## Authentication, admin and API security

- Passwords use bcrypt; JWTs include `sub`, `exp`, `type=access` and a unique `jti`.
- Logout revokes `jti` server-side; revoked tokens are rejected on every authenticated request.
- Admin endpoints depend on `get_current_admin`; users cannot change their own role or deactivate
  themselves, and admin actions are written to `audit_logs`.
- Public registration creates citizens in production; `ADMIN_EMAILS` is a local bootstrap convenience
  only. Provision production admins with `app.scripts.create_admin`, which reads the password from
  `ADMIN_PASSWORD` or a hidden prompt and never accepts it as a CLI argument.
- Expired `revoked_tokens` rows are pruned on startup; active revocations are untouched.
- Production disables Swagger, ReDoc and OpenAPI publication.
- CORS allows only explicit trusted HTTPS origins in production; localhost regex, wildcard origins and
  credentialed CORS are not used.
- `TrustedHostMiddleware`, security headers, request IDs and consistent JSON errors are installed.

## Backups and migrations

Migrations in `backend/app/db/migrations.py` are additive and idempotent. Applied versions are recorded
in `schema_migrations`; no migration drops tables, deletes rows or rewrites data. Local development keeps
startup migrations enabled by default. Production must set `RUN_DB_MIGRATIONS_ON_STARTUP=false` and run
`cd backend && python -m app.scripts.migrate_db` exactly once before starting application workers. Take a
backup before running a migration or deployment. See `docs/STAGING_DEPLOYMENT.md` for the staged order.

SQLite (local):

```bash
cd backend
.venv/bin/python -m app.scripts.backup_db --label pre-migration
```

The SQLite helper uses the online backup API and verifies `PRAGMA integrity_check` before keeping the
snapshot. Backups are written to `backend/backups/` and are gitignored.

PostgreSQL (production): use the managed provider's PITR feature or `pg_dump` from a read replica, for
example:

```bash
pg_dump "$DATABASE_URL" -Fc -f backup.dump
```

Never place the expanded URL in logs or tracked files.

## Git safety

- Repository initialised locally with a safe `.gitignore`.
- Excluded: `.env` files, `*.db`, `*.sqlite*`, `backups/`, `*.log`, runtime PID/state files, virtualenvs,
  caches, uploads and editor files.
- Secret scan: `python3 backend/tests/check_secrets.py`.

## Data note

Synthetic `*.invalid` users and clearly-labelled demo/smoke complaints remain in
`backend/local_agent.db`. Nothing was deleted. Set `SEED_DEMO_DATA=false` in production and migrate only
data you intentionally want to keep.

## Verification commands

```bash
bash backend/tests/run_checks.sh --fallback
# To verify any specific interpreter without touching backend/.venv:
PYTHON_BIN=/path/to/python3.11 bash backend/tests/run_checks.sh --fallback
cd backend && .venv/bin/python tests/smoke_test.py
cd backend && .venv/bin/python tests/test_fallback.py
cd backend && .venv/bin/python tests/test_rate_limit_strategy.py
```
