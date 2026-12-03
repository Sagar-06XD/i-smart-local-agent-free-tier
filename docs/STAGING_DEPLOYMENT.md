# Staging deployment preparation (Phase 1)

Last reviewed: 2026-11-30. This document describes a safe staging procedure.
**No deployment, image build, container start, provisioning, database migration,
or database access was performed during Phase 1.**

## Scope

Phase 1 adds deployment configuration only:

- Python 3.11 backend image definition using `backend/constraints-python3.11.txt`.
- Placeholder-only staging environment example: `deploy/staging.env.example`.
- HTTPS reverse-proxy template: `deploy/nginx/staging.conf`.
- Explicit `migrate` and `serve` container commands.
- Production guards for PostgreSQL-only SQL URLs, demo seeding, startup
  migrations, Redis readiness, and cloud upload storage.

The frontend remains a static site. In staging it is served by the reverse
proxy from a read-only volume; the Python image contains the backend API only.

## Required values before staging

Copy the shape of `deploy/staging.env.example` into your secret manager and
replace every `REPLACE_WITH_*` or scanner-allowlisted placeholder. Never write
real values into tracked files or pass them through chat.

Minimum production-safe values:

| Variable | Requirement |
|---|---|
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `JWT_SECRET_KEY` | Injected strong secret, at least 32 characters |
| `SQL_DATABASE_URL` | Managed PostgreSQL `postgresql+asyncpg://...`; SQLite is rejected |
| `REDIS_URL` | Managed Redis/Valkey URL |
| `RATE_LIMIT_BACKEND` | `redis` |
| `ALLOWED_ORIGINS` | Explicit HTTPS origin(s) |
| `ALLOWED_HOSTS` | Explicit staging hostname(s) |
| `TRUST_PROXY_HEADERS` | `true` only when traffic arrives through the trusted proxy |
| `FORWARDED_ALLOW_IPS` | Proxy container/network CIDR, not loopback-only and not a placeholder; the entrypoint fails closed when this is missing |
| `SUPABASE_URL` | Real `https://` Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Server-side secret; never exposed to the frontend. The anon key alone is not sufficient for uploads/deletes |
| `SUPABASE_STORAGE_BUCKET` | `complaint-images` |
| `SUPABASE_STORAGE_PUBLIC` | `true` for a public-read bucket, `false` for signed URLs |
| `SEED_DEMO_DATA` | `false` |
| `RUN_DB_MIGRATIONS_ON_STARTUP` | `false` |

## Deployment order (to be executed only in a real staging environment)

The entrypoint commands are `docker-entrypoint.sh migrate` for the one-off schema
step and `docker-entrypoint.sh serve` for application workers. Set
`RUN_DB_MIGRATIONS_ON_STARTUP=false` in the injected staging environment.

`deploy/nginx/staging.conf` proxies to `backend:8000`. That hostname is a Docker
DNS alias, not a public hostname: the API container and nginx must share a Docker
network, and the API container must be attached with the alias `backend`. If you
use Docker Compose instead of the commands below, the backend service must be
named `backend` on the same network as nginx.

1. Create the shared network once (skip if your orchestrator already provides an
   equivalent network and `backend` alias):

   ```bash
   docker network create smartagent-staging
   ```

2. Build the backend image from the repository root. The Dockerfile pins Python
   `3.11.18` and installs `backend/requirements.txt` with
   `backend/constraints-python3.11.txt`.

3. Run the migration step once as a one-off container/task on the shared network:

   ```bash
   docker run --rm --network smartagent-staging \
     --env-file /path/to/injected/staging.env \
     ai-smart-local-agent:staging migrate
   ```

   This command validates production database settings only, so unrelated
   application secrets are not required for the schema step. Application startup
   still performs full production validation. The existing idempotent migration
   set is serialized by a PostgreSQL advisory lock; it does not seed demo data
   and does not delete or rewrite existing rows.

4. Only after the migration task succeeds, start application workers with the
   same network alias nginx will resolve:

   ```bash
   docker run --name smartagent-backend --network smartagent-staging \
     --network-alias backend \
     --env-file /path/to/injected/staging.env \
     ai-smart-local-agent:staging serve
   ```

   The `serve` command never runs migrations. `WEB_CONCURRENCY` controls worker
   count. When `TRUST_PROXY_HEADERS=true`, `FORWARDED_ALLOW_IPS` must be a real
   non-loopback proxy CIDR on that network; an unset, loopback-only, or
   placeholder value fails closed before uvicorn starts.

5. Start the nginx reverse proxy on the same `smartagent-staging` network with
   `deploy/nginx/staging.conf` mounted at `/etc/nginx/conf.d/default.conf`, TLS
   certificates mounted read-only under `/etc/nginx/certs`, and the static
   `frontend/` directory mounted read-only under `/usr/share/nginx/html`. The
   proxy container must be able to resolve `backend` through Docker DNS.

No frontend build step is required. If `SMART_API_BASE_URL` is empty, the
frontend uses same-origin `/api` paths through the reverse proxy.

## Verification plan

Use these checks after a real staging deployment:

```bash
curl -fsS https://staging.example.invalid/api/health/live
curl -fsS https://staging.example.invalid/api/health/ready
```

`/api/health/ready` now includes both `database` and `rate_limit`. A missing or
unreachable Redis backend returns HTTP 503 instead of a false healthy state.

Also verify:

- registration cannot self-grant admin;
- login, authenticated complaint creation, and cloud-backed upload work;
- repeated requests hit the Redis-backed limiter across all workers;
- `/docs`, `/redoc`, and `/openapi.json` are unavailable;
- `/uploads/` is not served by the proxy in production.

## Backups and rollback

Take a provider-level PostgreSQL backup before any real migration. The one-off
migration command is additive and versioned, but rollback should be handled by
stopping new workers and restoring the provider backup if a schema change is
ever rolled back. Never force-push, delete rows, or reconfigure the live
database to “undo” a deployment.

## Phase 1 safety notes

- `backend/.env` was not read or modified.
- No database connection, schema change, or record access occurred.
- No image was built and no container was started.
- No server was started and no network port was exposed.
- Local development behavior is preserved through `scripts/start_local.sh`,
  which now runs the same one-off migration command before starting uvicorn.
