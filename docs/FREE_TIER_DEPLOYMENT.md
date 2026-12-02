# Free-tier public deployment (Render + Neon + Upstash + S3-compatible storage + Cloudflare Pages)

Status: **prepared, not deployed**. No account, resource, credential, migration,
or administrator was created while preparing this document.

This path targets a public demo at **₹0** using only free plans. It does not
require a paid Render shell, a paid database, a paid Redis instance, or paid
object storage. It deliberately excludes the optional PyTorch /
`sentence-transformers` stack; the deterministic local NLP fallback remains
active.

## Architecture

| Layer | Provider | Free-tier constraint |
|---|---|---|
| Frontend | Cloudflare Pages | Static `frontend/` directory; build-time API origin |
| API | Render Free Web Service (Docker) | 512 MB RAM, 0.1 CPU, one worker, sleeps when idle |
| SQL | Neon Free PostgreSQL | Pooled URL for the app, direct URL for migrations |
| Rate limits | Upstash Free Redis | TLS `rediss://` URL; shared across workers |
| Uploads | Card-free S3-compatible storage | Supabase Storage Free (1 GB) is the safest no-card option; a public bucket URL serves the images |

The SQL store must be PostgreSQL in production. SQLite, local uploads, demo
seeding, and startup migrations are rejected by the application's production
guards.

## Storage blocker under strict ₹0

Cloudflare R2 has a free usage tier, but activating R2 still requires completing
a billing checkout with a payment method. Because this deployment forbids
payment methods, **R2 cannot be used as-is without violating the ₹0 rule**.

Card-free S3-compatible alternatives:

| Option | Free allowance | Notes |
|---|---|---|
| Supabase Storage Free | 1 GB | No card required; S3-compatible; public bucket URL; free projects pause after one week of inactivity; recommended |
| Backblaze B2 Free | 10 GB storage, free egress up to 3x stored | S3-compatible; public bucket URL; Backblaze B2 billing references a credit card on file, so confirm at signup that no payment method is required before using it |

Both use the existing `CLOUD_STORAGE_*` settings:

- `CLOUD_STORAGE_PROVIDER=s3`
- `CLOUD_STORAGE_REGION=<provider region>`
- `CLOUD_STORAGE_ENDPOINT_URL=<provider S3 endpoint>`
- `CLOUD_STORAGE_PUBLIC_BASE_URL=<public bucket URL base>`

Do not add a payment method just to enable R2. If neither card-free option is
acceptable, image uploads cannot be deployed within the stated constraint.

## External resources that must be created

Creating any of these is an external action and requires explicit approval.

1. **New GitHub repository** for this candidate (not a push to the existing
   `main`). Suggested name: `ai-smart-local-agent-free-tier`. Render and
   Cloudflare Pages both deploy from this repository.
2. **Neon project** with one database and role. Collect both connection strings:
   - pooled host containing `-pooler` → `SQL_DATABASE_URL` for Render;
   - direct host without `-pooler` → migrations and administrator provisioning.
3. **Upstash Redis database** with TLS enabled. Collect its `rediss://` URL.
4. **Object storage (card-free alternative required).** The prepared R2 shape is:
   bucket plus an S3 API token scoped to that bucket, public read access
   (`r2.dev` or a custom domain), endpoint
   `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`, and region `auto`. R2
   requires a billing checkout with a payment method, so under strict ₹0 use a
   card-free S3-compatible provider instead. Supabase Storage Free is the
   safest choice (no card, 1 GB); Backblaze B2 Free (10 GB) is an alternative
   only if signup confirms no payment method is required. Both work with the
   same `CLOUD_STORAGE_*` variables.
5. **Render Free Web Service** created from the new repository using the
   repository `Dockerfile`.
6. **Cloudflare Pages project** created from the same repository with output
   directory `frontend`.

Keep every generated password, token, and connection string in the provider's
secret/environment settings. Do not put them in this repository, a Dockerfile,
frontend files, logs, or chat.

## Values to prepare (placeholders only)

Use `deploy/free-tier.env.example` as the shape. Replace every `REPLACE_WITH_*`
value inside Render's environment settings.

| Variable | Value |
|---|---|
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `JWT_SECRET_KEY` | Random secret, at least 32 characters, stored only in Render |
| `ALLOWED_ORIGINS` | Exact Pages origin, e.g. `https://<project>.pages.dev` |
| `ALLOWED_HOSTS` | `<render-service>.onrender.com,localhost,127.0.0.1` |
| `SQL_DATABASE_URL` | Neon **pooled** URL; `sslmode`/`channel_binding` are normalized for asyncpg automatically |
| `REDIS_URL` | Upstash `rediss://...` URL |
| `RATE_LIMIT_ENABLED` | `true` |
| `RATE_LIMIT_BACKEND` | `redis` |
| `TRUST_PROXY_HEADERS` | `false` unless Render proxy CIDRs are confirmed |
| `CLOUD_STORAGE_PROVIDER` | `s3` for Backblaze B2 or Supabase Storage |
| `CLOUD_STORAGE_REGION` | Provider region (B2 example: `us-west-004`) |
| `CLOUD_STORAGE_ENDPOINT_URL` | Provider S3 endpoint |
| `CLOUD_STORAGE_PUBLIC_BASE_URL` | Public bucket URL base (no trailing slash) |
| `CLOUD_STORAGE_BUCKET` | Bucket name |
| `CLOUD_STORAGE_ACCESS_KEY` / `CLOUD_STORAGE_SECRET_KEY` | Provider S3 key pair |
| `GEMINI_API_KEY` | Empty to use the local fallback; optional if a free key is available |
| `SEED_DEMO_DATA` | `false` |
| `RUN_DB_MIGRATIONS_ON_STARTUP` | `false` |
| `WEB_CONCURRENCY` | `1` |
| `PORT` | `10000` (Render injects this; the entrypoint honours it) |

`ALLOWED_HOSTS` includes `localhost` and `127.0.0.1` so Render's internal health
probe is accepted even if it does not send the public hostname. Host checks
still reject every other host.

## Deployment order

### 1. Publish the candidate to the new repository

Push the candidate contents (without local `.env`, databases, caches, uploads,
or the existing repository history). The existing `main` branch must not be
modified. Render and Pages should track the new repository's deployment branch.

### 2. Create Neon and apply the schema externally

Render Free has no shell. Run the migration from a trusted machine or a
free GitHub Actions workflow using the **direct** Neon URL:

```bash
cd backend
SQL_DATABASE_URL="postgresql://...direct..." \
  python -m app.scripts.migrate_db
```

The migration command validates only database settings, applies the idempotent
migration set once, and never seeds demo data. Keep
`RUN_DB_MIGRATIONS_ON_STARTUP=false` in Render.

Then provision a separate presentation administrator, again with the direct
URL, never by copying the local demo database:

```bash
cd backend
SQL_DATABASE_URL="postgresql://...direct..." \
ADMIN_PASSWORD="<strong one-off password>" \
  python -m app.scripts.create_admin \
  --email "<admin-email>" --full-name "<display name>"
```

The password is never accepted as a CLI argument, printed, or stored in plain
text. Set a unique password and keep it out of chat and source control.

### 3. Create the Render service

- Environment: Docker.
- Repository: the new deployment repository.
- Branch: the deployment branch.
- Dockerfile path: `Dockerfile`.
- Health check path: `/api/health`.
- Instance type: Free.
- Environment variables: `deploy/free-tier.env.example` shape, with real values
  entered only in Render.
- Do not enable auto-deploy on the existing repository.

Render injects `PORT`; the container entrypoint binds `0.0.0.0:$PORT` with one
worker. The image installs only `backend/requirements.txt` (no PyTorch).

### 4. Create the Cloudflare Pages project

- Repository: the new deployment repository.
- Framework preset: None.
- Build command:
  `SMART_API_BASE_URL=https://<render-service>.onrender.com python3 scripts/generate_frontend_config.py`
- Output directory: `frontend`.

The build command bakes the Render origin into
`frontend/scripts/core/config.js`. No secret is embedded. If the Render URL
changes, rebuild Pages with the new value.

### 5. Create public bucket access

- Keep the bucket private for writes (the app uploads with its S3 key pair).
- Enable public read for this demo: a Supabase public bucket or a B2 public
  bucket, not a custom domain requirement.
- Set `CLOUD_STORAGE_PUBLIC_BASE_URL` to that public origin, with no trailing
  slash. Supabase example:
  `https://<project-ref>.supabase.co/storage/v1/object/public/<bucket>`.
- Public demo buckets are rate-limited and have no SLA; document that as a demo
  limitation.

### 6. Verify

```bash
curl -fsS https://<render-service>.onrender.com/api/health
curl -fsS https://<render-service>.onrender.com/api/health/live
curl -fsS https://<render-service>.onrender.com/api/health/ready
```

`/api/health/ready` must return HTTP 200 with `database=true` and
`rate_limit=true`. Then exercise the public site:

- register a new citizen;
- log in and log out;
- submit a complaint with a photo;
- confirm the image URL resolves from the public storage base;
- open tracking/dashboard views;
- log in as the provisioned admin and update a complaint status;
- open the GIS/map page;
- switch English/Hindi and confirm persistence;
- confirm `/docs`, `/redoc`, and `/openapi.json` return 404;
- confirm a citizen cannot reach admin endpoints.

## Known free-tier limitations

- Render Free sleeps after inactivity; the first request after sleep is slow.
- One worker is intentional for 512 MB. Do not add PyTorch / Sentence
  Transformers to the default image.
- `TRUST_PROXY_HEADERS=false` means rate limits use Render's proxy address, so
  limits are coarse but not spoofable. Enabling forwarded headers requires
  Render's actual proxy CIDRs; never use `*`.
- Neon Free may suspend idle computes. The SQL engine uses `pool_pre_ping=True`
  to replace stale pooled connections.
- `r2.dev` is rate-limited and has no SLA, and R2 itself requires a payment
  method at checkout. Use a card-free provider for a strict ₹0 demo. A custom
  domain remains the production path for any provider.
- Backblaze B2 Free has 10 GB storage and egress capped at 3x stored data;
  Supabase Storage Free has 1 GB and pauses after a week of inactivity.
- Cloudflare Pages preview deployments have different origins. Add each exact
  preview origin to `ALLOWED_ORIGINS` if previews need API access.

## Rollback

- Keep the previous Render deploy and Pages deployment; roll back in the
  provider dashboards.
- Stop new workers before restoring a database backup.
- The migration set is additive, but restore from a Neon backup/PITR rather
  than attempting to drop columns in place.
- Never force-push the existing repository's `main`.

## Security notes

- No secret is stored in source, Git, frontend files, Docker images, or logs.
- Production rejects SQLite, local uploads, demo seeding, startup migrations,
  wildcard CORS, non-HTTPS origins, and the in-memory rate limiter.
- Uploads use the S3 API; the browser only receives the public object URL.
- The backend normalizes Neon `sslmode` to asyncpg's `ssl` argument and drops
  the unsupported `channel_binding` parameter.
- Uploads to R2 or a custom S3-compatible endpoint request checksums only when
  required and use path-style bucket addressing, because some providers do not
  implement botocore's default full-object CRC-32 `PutObject` checksum. AWS S3
  keeps the SDK defaults.
