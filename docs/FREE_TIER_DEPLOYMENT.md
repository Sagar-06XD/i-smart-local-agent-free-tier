> **Review note:** This manifest was reviewed on 2026-12-02. Provider resources
> may already exist; confirm each dashboard before provisioning anything new.
>
> **STOP CONDITION:** Replace every `REPLACE_WITH_*` marker before deployment.
> If any marker remains, stop and do not deploy. The application's exact-string
> placeholder validator is narrow and does not catch every marker.

# Free-tier public deployment manifest (corrected for review)

Status: **existing public deployment identified; provider settings remain
unverified.** On 2026-12-03, the supplied Cloudflare Pages frontend and Render
health endpoint both responded with HTTP 200. The live health response reported
`gemini_configured=false`, and readiness reported `database=true` but
`rate_limit=false`. This manifest documents the free-tier deployment settings;
it does not establish that Gemini or Supabase operations work. No provider
credentials are stored in this repository.

Target: public demo at **strict ₹0** using only free plans, with no payment
method, no paid feature, and no silent paid fallback. If any provider requires a
payment method, stop and report instead of continuing.

## Architecture

| Layer | Provider | Free-plan choice |
|---|---|---|
| Frontend | Cloudflare Pages Free | Static `frontend/` output; build-time API origin |
| API | Render Free Web Service (Docker) | 512 MB, 0.1 CPU, one worker, idle spin-down |
| SQL | Neon Free PostgreSQL | Pooled URL for the app; direct URL for migrations/admin |
| Rate limits | Upstash Free Redis | TLS `rediss://` URL shared by workers |
| Uploads | Supabase Storage Free | Storage REST API; public or signed URLs |
| One-off jobs | GitHub Actions Free | Manual-dispatch database migration workflow (`.github/workflows/migrate-db.yml`); administrator provisioning remains a separate approved step |

The application requires PostgreSQL in production. SQLite, local uploads, demo
seeding, startup migrations, non-HTTPS CORS origins (including bare `*`), and
selecting the in-memory rate limiter as the configured production backend are
rejected by production validation. If Redis becomes unavailable at runtime, a
bounded per-process in-memory limiter takes over and readiness explicitly
reports degraded mode; it is not shared across workers or instances. The
validator checks only the HTTPS prefix for origins, so `https://*` still needs
a manual exact-origin review.

## 1. Render environment audit

This list was checked against `backend/app/core/config.py`,
`deploy/docker-entrypoint.sh`, `backend/app/main.py`, and
`backend/app/modules/storage/service.py`.

### Startup-validated values (production boot fails closed)

| Render variable | Read by | Validation / why required |
|---|---|---|
| `APP_ENV=production` | `Settings.app_env` / `is_production` | Enables production validation and disables local bootstrap |
| `DEBUG=false` | `Settings.debug` | Production rejects `true` |
| `JWT_SECRET_KEY` | `Settings.jwt_secret_key` | Must be a real secret of 32+ characters; never auto-generated in production |
| `ALLOWED_ORIGINS` | CORS middleware | Exact Pages HTTPS origin; production rejects empty, `null`, and non-HTTPS entries |
| `ALLOWED_HOSTS` | `TrustedHostMiddleware` | Validator requires a non-empty list; the middleware then enforces the exact hosts. Include the Render hostname plus loopback probe names |
| `SQL_DATABASE_URL` | async SQLAlchemy engine | Validator requires a normalized `postgresql+asyncpg://` URL; the Neon pooled URL is the deployment choice, not a code requirement |
| `REDIS_URL` | shared rate limiter | Validator requires a non-empty value when `RATE_LIMIT_BACKEND` is `redis`/`auto`; it does not enforce TLS, so use Upstash `rediss://` operationally |
| `RATE_LIMIT_ENABLED=true` | rate limiter | Production rejects `false` |
| `RATE_LIMIT_BACKEND=redis` | rate limiter | Selecting `memory` directly is rejected in production; Redis failures switch to the bounded fallback |
| `SUPABASE_URL` | `Settings.supabase_url` | Real `https://` project URL; required in production |
| `SUPABASE_SERVICE_ROLE_KEY` | Storage REST credentials | Real server-side secret; required in production. The anon key alone is rejected for uploads/deletes |
| `SUPABASE_STORAGE_BUCKET` | `Settings.supabase_storage_bucket` | Defaults to `complaint-images`; bucket existence is an operational check |
| `SEED_DEMO_DATA=false` | startup seeding | Production rejects `true`; no demo DB copy |
| `RUN_DB_MIGRATIONS_ON_STARTUP=false` | startup | Production rejects startup migrations |

`validate_production_settings()` is called from the lifespan hook before the
application serves traffic; in production it raises `RuntimeError` for every
reported problem. It does **not** verify bucket existence, the Supabase
service-role key's validity, the bucket's public/private setting, the Redis TLS
scheme, or the spelling of the Render hostname. Those are deployment checks.

The `REPLACE_WITH_*` values in the example are documentation markers, not safe
secrets. The Supabase URL and service-role key reject `REPLACE_WITH_*`,
`replace-with-*`, and `your-*` markers at startup. The other settings use a small
exact-string placeholder set, so stop deployment if any marker remains.

### Runtime-required storage values

These values are read by the application. Startup validation checks their
presence and the HTTPS scheme, but not the bucket's existence or its access
policy.

| Render variable | Read by | Validation boundary |
|---|---|---|
| `SUPABASE_STORAGE_SIGNED_URL_TTL_SECONDS` | signed-URL builder | No startup check; defaults to 3600 and is clamped to at least 60 |
| `SUPABASE_STORAGE_PUBLIC` | URL builder | `true` returns public URLs and requires public-read on the bucket; `false` returns signed URLs |
| `MAX_UPLOAD_MB` | upload validator | Optional; defaults to 5 MB |

Render injects `PORT`; do not set a conflicting value. The entrypoint binds
`0.0.0.0:$PORT` and defaults to 8000 only when `PORT` is absent.

`TRUST_PROXY_HEADERS=false` is also set. With it false, `_client_ip()` uses
`request.client.host` and ignores `X-Forwarded-For`/`X-Real-IP`. On Render that
is the proxy/edge peer, so visitors arriving through the same peer share the
`auth`, `chat`, or `upload` budget for that minute. The Redis counters are
shared across workers, but the limits are **not per-end-user IP** and must not
be described as client-level. They remain non-spoofable because forwarded
headers are ignored. The entrypoint adds uvicorn `--proxy-headers` only when
this is true; enabling it requires `FORWARDED_ALLOW_IPS` with real Render proxy
CIDRs, never `*`, loopback-only, or a placeholder.

### Operational values with safe defaults (explicitly set for clarity)

| Render variable | Read by | Value / purpose |
|---|---|---|
| `APP_NAME` | OpenAPI title | Display name only |
| `WEB_CONCURRENCY=1` | container entrypoint | Defaults to 1; not app startup validation. Keep one worker for 512 MB |
| `LOG_LEVEL=INFO` | logging setup | Avoid debug logging in production |
| `JWT_ALGORITHM=HS256` | JWT encode/decode | Must match the token signer |
| `ACCESS_TOKEN_EXPIRE_MINUTES=1440` | JWT lifetime | Production rejects values above 1440 |
| `AUTH_RATE_LIMIT_PER_MINUTE=20` | rate limiter | Auth endpoint budget |
| `CHAT_RATE_LIMIT_PER_MINUTE=40` | rate limiter | Chat endpoint budget |
| `UPLOAD_RATE_LIMIT_PER_MINUTE=30` | rate limiter | Upload endpoint budget |
| `GEMINI_API_KEY` | AI router | Set a valid key in Render to enable Gemini; an empty key keeps Gemini disabled and local NLP active |
| `GEMINI_MODEL` | health/status display | `gemini-2.5-flash`; used for Gemini requests when the key is configured |
| `SIMILARITY_THRESHOLD=0.78` | local duplicate scoring | Used by the deterministic fallback |
| `MAX_UPLOAD_MB=5` | upload validation | Below Supabase's 50 MB Free limit |
| `DEFAULT_CITY`, `DEFAULT_MAP_LAT`, `DEFAULT_MAP_LNG`, `DEFAULT_MAP_ZOOM` | GIS defaults | Bhopal demo defaults |
| `MUNICIPAL_INTEGRATION_ENABLED=false` | municipal adapter | Must stay disabled without written authorization |
| `MUNICIPAL_AUTHORIZATION_CONFIRMED=false` | municipal validator | No authorization claimed |
| `MUNICIPAL_ADAPTER=disabled` | municipal adapter | No invented adapter |

### Removed because they are unnecessary or misleading

| Variable | Reason removed from the Render manifest |
|---|---|
| `MONGODB_URI`, `MONGODB_DB_NAME` | MongoDB is optional. `MONGODB_URI` defaults to empty and the app selects `SQLComplaintRepository`. No MongoDB resource is provisioned. |
| `ADMIN_EMAILS` | Only consulted in non-production code paths; production admin access is the database role, not an email allowlist. |
| `EMBEDDING_MODEL_NAME` | Only used if the optional `sentence-transformers` package is importable. It is not installed in the default image. |
| `API_V1_PREFIX` | Read into settings but unused; routers hardcode `/api`. Keeping it implies a routing effect that does not exist. |
| `FORWARDED_ALLOW_IPS` | Only read when `TRUST_PROXY_HEADERS=true`, which is intentionally false. |
| `MUNICIPAL_API_BASE_URL`, `MUNICIPAL_API_TOKEN`, `MUNICIPAL_TIMEOUT_SECONDS` | Only validated/used when municipal integration is enabled; it is disabled. |

Important: when `APP_ENV=production`, the local `.env` bootstrap is a no-op. The
application therefore relies on the Render environment for every required value;
missing values are not repaired from local defaults. This is intentional and
fails closed.

## 2. Supabase Storage integration

The backend talks to Supabase Storage through its Storage REST API, not through
S3 compatibility keys. Only three values are required to boot production:

```text
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<server-side secret>
SUPABASE_STORAGE_BUCKET=complaint-images
```

Create the bucket once in the Supabase dashboard (**Storage → New bucket**).
The application never creates buckets. If the bucket does not exist, uploads
fail with HTTP 503.

`SUPABASE_ANON_KEY` is optional. It is not sufficient for server-side uploads
and deletes because those operations need the service-role credentials (or
unsafe public write policies on the bucket). Keep the service-role key only in
Render's environment; never put it in Git, the frontend, Docker images, logs, or
chat. Use a dedicated Supabase project for this demo.

### Object layout and URLs

Objects are stored under `uploads/<uuid>.<jpg|jpeg|png|webp>` inside the
configured bucket. The backend returns:

```text
# SUPABASE_STORAGE_PUBLIC=true (default)
https://<project-ref>.supabase.co/storage/v1/object/public/complaint-images/uploads/<uuid>.<ext>

# SUPABASE_STORAGE_PUBLIC=false
https://<project-ref>.supabase.co/storage/v1/object/sign/complaint-images/uploads/<uuid>.<ext>?token=...
```

With a private bucket, signed URLs expire after
`SUPABASE_STORAGE_SIGNED_URL_TTL_SECONDS` (default 3600). A stored complaint
image then needs `GET /api/storage/url?key=uploads/<uuid>.<ext>` to obtain a
fresh URL. Public buckets return stable URLs and need no refresh.

### Upload and delete behavior

- `POST /api/storage/upload` (authenticated) accepts up to four validated
  images and returns `{"urls": [...]}`.
- `GET /api/storage/url?key=...` (authenticated) resolves a stored key or URL to
  a fresh public or signed URL.
- `DELETE /api/storage/upload` (admin only) deletes one image by URL or object
  key. Only keys under `uploads/` are accepted, and references must belong to
  the configured project and bucket.
- Images are validated by magic bytes and by extension before upload; the
  client-supplied `Content-Type` is never trusted.
- The application limit is 5 MB (`MAX_UPLOAD_MB=5`), below Supabase Free's
  per-file limit.
- Provider errors are logged by exception class only; secrets, URLs and object
  paths are never written to logs. Upload and delete failures return HTTP 503
  and never fall back to local disk in production.

## 3. Bucket exposure

With `SUPABASE_STORAGE_PUBLIC=true` the bucket must allow public read, and
**anyone who knows or obtains an object URL can view that complaint image
without authentication**. Object names are random UUIDs, which makes guessing
impractical, but they are not access-controlled and URLs can be copied, shared,
indexed, or leaked.

This is a demo trade-off, not a privacy guarantee:

- Do not upload identity documents, faces, number plates, addresses, or other
  sensitive personal data to this public demo.
- Treat every uploaded complaint photo as public.
- For stronger privacy, set `SUPABASE_STORAGE_PUBLIC=false` and configure the
  bucket as private. Signed URLs then expire, and the app must refresh them
  through `GET /api/storage/url`.

## 4. Lightweight NLP fallback (no PyTorch on Render)

The default image intentionally excludes the ML stack:

- `backend/requirements.txt` is the core runtime and does **not** install
  `sentence-transformers`, PyTorch, Transformers, NumPy, or SciPy.
- `backend/requirements-ai.txt` is optional and is not installed by the
  `Dockerfile`.
- `backend/app/modules/ai/local_nlp.py` imports `SentenceTransformer` inside a
  guarded `try/except`; when absent, `text_similarity()` uses deterministic
  English/Hindi/romanized token overlap.
- No other application module imports torch/transformers/sentence-transformers.
- `GEMINI_API_KEY=""` keeps the AI router on the local fallback; no Gemini
  network call is made.

This preserves bilingual classification, replies, and duplicate scoring within
the 512 MB Render Free limit.

## 5. Cloudflare Pages build verification

Exact Pages settings:

| Setting | Value |
|---|---|
| Repository | the new private deployment repository |
| Production branch | `deploy/free-tier-candidate` |
| Framework preset | None |
| Root directory | blank / repository root |
| Build command | `SMART_API_BASE_URL=https://<render-service>.onrender.com python3 scripts/generate_frontend_config.py` |
| Build output directory | `frontend` |

Why this works:

- Pages runs the build command from the repository root when Root directory is
  blank; `scripts/generate_frontend_config.py` resolves the repository root via
  `Path(__file__).resolve().parents[1]`.
- The script uses only the Python standard library (`argparse`, `json`,
  `pathlib`, `os`); no `pip install`, framework, or Node build is needed.
- Cloudflare's current Pages build image defaults to Python 3.13.3, which runs
  this script. `python3` is available. The script is idempotent: it replaces the
  single `var configured = ...;` line and can be run twice.
- The command writes the Render origin into
  `frontend/scripts/core/config.js`; `frontend/` is then uploaded as static
  assets. No secret is embedded.
- A local dry run produced the expected line:
  `var configured = "https://i-smart-local-agent-api.onrender.com";`
  and a second run did not duplicate the marker.
- Pages does not need a live Render service for this build. Create Pages first
  with the intended Render hostname, then set Render's `ALLOWED_ORIGINS` to the
  exact Pages origin. If Render's actual hostname differs, rebuild Pages.
- If the Render URL changes, rebuild Pages with the new value.

The Pages project is static only; it does not run Python at request time and
does not use Pages Functions.

## 6. Free-tier limits and overage risk

No paid plan or payment method is part of this manifest. If any provider
demands a card to create a free resource, stop and report rather than entering
one. These are the limits that matter for this demo; monitor them in each
dashboard.

| Provider | Free allowance | What happens at/over the limit |
|---|---|---|
| Render (Hobby workspace) | 750 Free instance hours/month (workspace-wide); **5 GB outbound bandwidth/month included workspace-wide**, then $0.15/GB; 500 build-pipeline minutes/month workspace-wide, then $5 per 1,000 | **Without a payment method, Render suspends all Free services for the rest of the month when bandwidth is exhausted.** Build-minute exhaustion disables new builds (existing services keep running). Instance-hour exhaustion suspends Free web services until next month. |
| Render Free web service | 512 MB RAM, 0.1 CPU, one worker; spins down after 15 min idle; ephemeral filesystem | Cold start ~1 minute; local files lost on restart/spin-down. External Neon/Supabase stores are required. Render may also suspend a Free service that initiates unusually high external traffic (database/object-storage/API), so keep demo usage modest. |
| Neon Free | 100 projects; 1 GB Postgres storage/project (20 GB account total); 100 CU-hours/project/month; 5 GB egress/project/month; scale-to-zero after 5 min; no inactivity pause | Exhausting CU-hours or egress suspends compute until next month; exceeding storage blocks writes. No card; no automatic paid upgrade. |
| Upstash Redis Free | 1 database; 250 MB data; 10 GB/month bandwidth; 500,000 commands/month | Free plan is capped; expect throttling/errors rather than a paid overage. No card unless upgrading. |
| Supabase Free | 2 active projects; 1 GB file storage; **5 GB uncached egress and 5 GB cached egress per organization (separate quotas)**; 50 MB max file; 500 MB database (unused); projects pause after 1 week of inactivity | No payment method means no paid overage; expect restrictions/pause. A paused project must be restored manually, and public image URLs stop working while paused. |
| Cloudflare Pages Free | 500 builds/month; 20,000 files; 1 concurrent build; 25 MiB max asset | Build limit blocks further builds until next month; static delivery is not billed like Render bandwidth. No card. |
| GitHub Actions (private repo) | 2,000 minutes/month | Manual-dispatch database migration workflow; administrator provisioning is separate; no card. |

### Render bandwidth is the main overage risk

The frontend is served by Cloudflare Pages and complaint images are served by
Supabase public URLs, so Render bandwidth is mostly API JSON (auth, complaints,
GIS, chat). That keeps usage well below 5 GB for a small demo. Still:

- Every API response, including health checks and error responses, counts toward
  Render outbound bandwidth.
- A traffic spike, large JSON/list responses, or repeated large downloads can
  exhaust 5 GB.
- With **no payment method**, the consequence is a free-service suspension, not
  a charge, but the public demo goes down for the rest of the month.
- Do not add a payment method to "fix" an overage; that would violate strict ₹0.
- Monitor Render's **Billing → Monthly Included Usage** and reduce traffic or
  pause the demo before the limit.

Supabase egress is the second risk. Free includes separate **5 GB uncached** and
**5 GB cached** egress allowances per organization. Public image delivery can be
served from Supabase's cache and consume the cached allowance; uncached requests
consume the other quota. At a 5 MB upload limit, roughly 1,000 full-size uncached
image views can approach one 5 GB allowance. Keep demo images small, avoid bulk
downloads, and monitor both quotas.

## Initial provisioning order (reference)

The GitHub Actions database migration workflow exists at
`.github/workflows/migrate-db.yml` and is manual-dispatch only. It must be
reviewed and explicitly approved before anyone dispatches it.

> Review the workflow's complete YAML, permissions, secret handling, and commands
> before dispatching it. The `NEON_DIRECT_URL` secret must be configured.

1. **Use the new private repository** for Render and Pages. Do not push the
   original repository's `main`.
2. **Create Neon, then apply the schema with the existing workflow only after it
   has been reviewed and explicitly approved (preferred).** Store the
   **direct** Neon URL as the `NEON_DIRECT_URL` GitHub Secret; the workflow
   exposes it to the job as `SQL_DATABASE_URL` and runs from `backend/`:
   ```bash
   python -m app.scripts.migrate_db
   ```
   Do not echo the URL. Keep `RUN_DB_MIGRATIONS_ON_STARTUP=false` in Render.
   Never seed demo data. If a local fallback is unavoidable, read the URL at a
   hidden prompt so it never enters shell history:
   ```bash
   read -rsp 'Direct Neon URL: ' SQL_DATABASE_URL; echo
   export SQL_DATABASE_URL
   python -m app.scripts.migrate_db
   unset SQL_DATABASE_URL
   ```
3. **Provision one separate presentation administrator only through an approved
   one-off process. The migration workflow does not create administrators.**
   If an admin-provisioning workflow is added later, store a unique one-off
   password as a GitHub Secret, expose it as `ADMIN_PASSWORD`, and run from
   `backend/`:
   ```bash
   python -m app.scripts.create_admin \
     --email "$ADMIN_EMAIL" --full-name "$ADMIN_FULL_NAME"
   ```
   `ADMIN_EMAIL` and `ADMIN_FULL_NAME` are non-secret repository variables. The
   CLI accepts required `--email` and `--full-name` (optional `--city`,
   `--ward`, and `--password-env`), reads `ADMIN_PASSWORD` from the environment
   or a hidden prompt, rejects passwords shorter than 8 characters, hashes the
   password before storage, and never accepts the password as a CLI argument.
   Do not copy the local demo database or temporary admin. For a local fallback,
   set only the direct URL at a hidden prompt and leave `ADMIN_PASSWORD` unset
   so the CLI prompts for the password:
   ```bash
   read -rsp 'Direct Neon URL: ' SQL_DATABASE_URL; echo
   export SQL_DATABASE_URL
   python -m app.scripts.create_admin \
     --email "<admin-email>" --full-name "<display name>"
   unset SQL_DATABASE_URL
   ```
4. **Create the Upstash Free Redis database.** Create one free database with TLS
   enabled and copy its `rediss://` connection URL. In Render, enter that URL as
   `REDIS_URL`; keep `RATE_LIMIT_ENABLED=true` and
   `RATE_LIMIT_BACKEND=redis`. Use the TLS `rediss://` form, not plaintext
   `redis://`, and store the URL only in Render's environment.
5. **Create the Supabase Storage bucket** `complaint-images` (public read when
   `SUPABASE_STORAGE_PUBLIC=true`), copy the project URL and the server-side
   service-role key, and keep them only in Render's environment. Treat all
   images as public unless you configure a private bucket instead.
6. **Create the Cloudflare Pages project** with Root directory blank, Framework
   preset None, the build command in section 5, and output directory `frontend`.
   Choose the intended Render hostname first. The Pages build only writes static
   configuration and does not call the API, so Pages can be created before Render
   is live. Record the exact Pages origin.
7. **Create the Render Free Web Service** from the new repository and branch,
   using the repository `Dockerfile`, health check `/api/health`, one worker, and
   the audited environment values. Set `ALLOWED_ORIGINS` to the exact Pages
   origin from step 6, and enter the Neon, Upstash, and Supabase values. Real
   secrets are entered only in Render.
8. **Finalize the URL pair and verify.** If Render assigned a hostname different
   from the one baked into Pages in step 6, rebuild Pages with the actual Render
   URL. Confirm Render's `ALLOWED_ORIGINS` is still the exact Pages origin, then
   run the verification checks. `ALLOWED_ORIGINS` cannot be finalized before the
   Pages URL exists; if Pages is recreated later, update Render and redeploy.

## Existing public service findings and remaining work

- Cloudflare Pages serves the specified public frontend and is connected to
  `Sagar-06XD/i-smart-local-agent-free-tier`.
- The specified Render API health endpoint is publicly reachable and reports
  PostgreSQL healthy. At initial inspection Redis readiness was false and
  Gemini was not configured. After deploying the bounded fallback, readiness
  reports HTTP 200 with `database=true`, `rate_limit=true`, and
  `rate_limit_mode=memory_fallback`; Redis itself remains unavailable and
  Gemini remains unconfigured.
- Set a valid Upstash `REDIS_URL` and `GEMINI_API_KEY` in Render's environment.
  Do not put either value in this repository or frontend.
- Supabase upload credentials/bucket access require a real authenticated
  upload test. No production data was written during the initial inspection.
- The rate-limit change does not alter the database schema; no migration is
  required for it.

## Verification after deployment (future)

```bash
curl -fsS https://<render-service>.onrender.com/api/health
curl -fsS https://<render-service>.onrender.com/api/health/live
curl -fsS https://<render-service>.onrender.com/api/health/ready
```

Expected response shapes from `backend/app/main.py`:

- `/api/health` returns `status`, `version` (`0.4.0`), `environment`,
  `gemini_configured`, `model`, `mongo_connected`, `complaint_store`,
  `default_city`, and `municipal_integration`.
- `/api/health/live` returns `{"status": "ok"}` and performs no dependency
  checks.
- `/api/health/ready` returns HTTP 200 when the database and configured rate
  limiter are available. When Redis is unavailable, the bounded local fallback
  keeps readiness HTTP 200 and reports `status=degraded`,
  `rate_limit_mode=memory_fallback`, and `rate_limit=true`. A database outage
  still returns HTTP 503.
- Unprefixed aliases `/health` and `/health/ready` also exist.

Then exercise registration/login, complaint submission with a photo, the
returned Supabase public URL, tracking/dashboard, admin status update, GIS,
English/Hindi persistence, `/docs`/`/redoc`/`/openapi.json` returning 404, and
citizen denial on admin endpoints.

## Preserved assets

- The original repository remains preserved locally on `main`; never push or
  force-push it.
- No local frontend/backend servers are started by this deployment guide.
- Changes belong only to `deploy/free-tier-candidate`; the original repository
  and its `main` branch remain untouched.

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
  non-HTTPS CORS origins (including bare `*`), and the in-memory rate limiter.
  The validator only checks the HTTPS prefix; it does not reject `https://*`, so
  use an explicit origin list.
- Uploads use the Supabase Storage REST API; the browser receives a public or
  signed object URL, never the service-role key.
- The backend normalizes Neon `sslmode` to asyncpg's `ssl` argument and drops
  the unsupported `channel_binding` parameter.
- The service-role key bypasses Row Level Security for storage operations, so it
  must stay in Render's environment only.
- A Supabase public bucket bypasses read access control for object URLs; see
  section 3.
- With no payment method, Render bandwidth/build overages suspend services or
  builds instead of creating a charge; do not add a card to avoid that.
