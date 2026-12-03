# AI SMART LOCAL AGENT

A futuristic, bilingual civic-technology platform for reporting, mapping and tracking urban issues. Default demo city: **Bhopal, Madhya Pradesh, India**. Other cities can be explored from the map search.

---

## Features

- **Premium responsive UI** — midnight navy, electric blue/cyan, glassmorphism, smooth motion, English/Hindi switching, accessible navigation.
- **Interactive GIS** — OpenStreetMap + Leaflet with labelled demo markers, live citizen reports, category/status filters, click-to-pin, GPS permission flow and Nominatim city search.
- **Issue reporting** — title, description, AI-assisted category suggestion, map/GPS location, up to 4 validated photos, instant unique tracking ID and confirmation panel.
- **LocalAI assistant** — Gemini API when configured, automatic local bilingual NLP fallback, complaint guidance, tracking help, typing indicator and chat history.
- **Citizen dashboard** — live complaint stats, charts, searchable history, status timeline, track-by-ID and profile/settings.
- **Admin command center** — verification, priority assignment, status updates with timeline notes, analytics and map monitoring.
- **Secure auth** — JWT access tokens, bcrypt password hashing, server-side logout revocation, role-based citizen/admin routes, protected APIs and RBAC checks on every admin endpoint.
- **Flexible storage** — Supabase Storage for production complaint images, validated local uploads in development.
- **Municipal readiness (opt-in)** — six BMC-ready categories, department routing, external reference IDs and status sync through a future official adapter. Disabled by default; no government access or partnership is assumed. See `docs/MUNICIPAL_INTEGRATION.md`.

---

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | HTML5, CSS3, Vanilla JavaScript (IIFE modules) |
| Backend | Python 3.11+ required for deployment (validated on 3.11.18), FastAPI, Pydantic v2 |
| Databases | SQL (SQLAlchemy + aiosqlite) for users/auth/fallback complaints; MongoDB (Motor) for complaint documents when reachable |
| GIS | OpenStreetMap + Leaflet 1.9.4, Nominatim geocoding |
| AI | Google Gemini (`google-genai`), local EN/HI NLP engine, optional Sentence Transformers similarity |
| Media | Supabase Storage (production) or local filesystem (development) |
| Auth | PyJWT + bcrypt |

> Only one complaint store is active at a time: MongoDB when `MONGODB_URI` is reachable, otherwise the SQL complaint table. There are no duplicate writes.

> **Supported runtime:** Python 3.11+ is the minimum for deployment. The exact tested set is pinned in `backend/constraints-python3.11.txt`; install the core runtime with `pip install -r requirements.txt -c constraints-python3.11.txt`. The default install is intentionally core-only: the optional semantic-similarity stack is in `backend/requirements-ai.txt` and is installed with `pip install -r requirements-ai.txt -c constraints-python3.11.txt` (it pulls PyTorch/Transformers and is not used by the Docker image). It was validated in a clean CPython 3.11.18 virtualenv with the complete test suite and `pip check`, and `pip-audit` found no known vulnerabilities. `asyncpg` (PostgreSQL), `redis` (shared rate limits) and `sentence-transformers` (semantic similarity) are optional production backends; `httpx` powers the Supabase Storage REST client and the test/audit scripts, and `pydantic-settings` is declared but unused. The original Python 3.9.6 environment was kept unchanged for local reference only: `constraints-python3.9.txt` is legacy and has 42 known vulnerabilities whose fixes require Python 3.10/3.11, so it must not be deployed.

---

## Quick start

### 1. Environment

```bash
# From the project root
cp .env.example backend/.env
```

Edit `backend/.env` as needed. In local development only, the app generates a strong `JWT_SECRET_KEY` once and appends it to `backend/.env` if it is missing. Production never auto-generates a secret: `APP_ENV=production` requires an explicitly injected key or startup fails. **Never commit `.env`.**

Key settings:

| Variable | Purpose | Default |
| --- | --- | --- |
| `SQL_DATABASE_URL` | SQL database | local SQLite file in `backend/` |
| `MONGODB_URI`, `MONGODB_DB_NAME` | MongoDB complaints (optional) | empty → SQL fallback |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` | Auth tokens | local auto-generated secret, HS256, 1440 min |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Gemini assistant | empty → local NLP fallback |
| `ADMIN_EMAILS` | Emails granted admin on registration | empty |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET` | Supabase Storage for complaint images | empty → local uploads in development; required in production |
| `DEFAULT_CITY`, `DEFAULT_MAP_LAT`, `DEFAULT_MAP_LNG` | Default city | Bhopal, 23.2599, 77.4126 |
| `SEED_DEMO_DATA` | Seed labelled synthetic reports | true (set `false` in production) |
| `APP_ENV`, `DEBUG`, `LOG_LEVEL` | Runtime profile | development, true, INFO |
| `ALLOWED_ORIGINS`, `ALLOWED_HOSTS` | CORS / Host allowlists | local dev origins; required in production |
| `RATE_LIMIT_ENABLED`, `*_RATE_LIMIT_PER_MINUTE` | Per-process sliding-window limits | true, 20/40/30 |
| `SMART_API_BASE_URL` (deploy-time) | Frontend API origin baked into `frontend/scripts/core/config.js` | empty → same-origin in production, `http://<host>:8000` on localhost dev |

### 2. Backend

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt -c constraints-python3.11.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Interactive API docs: <http://127.0.0.1:8000/docs>

The existing `backend/.venv` in this workspace is Python 3.9.6 (legacy, local reference only). For deployment, create a fresh Python 3.11+ environment as above; do not reuse the 3.9 environment or its constraints.

### 3. Frontend

Serve the `frontend/` folder over HTTP (Leaflet and the API client need a proper origin). Any static server works:

```bash
cd frontend
python3 -m http.server 8080
```

Open <http://localhost:8080/index.html>. API origin is resolved by `frontend/scripts/core/config.js`:

1. `SMART_API_BASE_URL` baked at deploy time, or a `<meta name="smart-api-base-url" content="...">` tag, wins.
2. Otherwise production uses same-origin (recommended behind a reverse proxy).
3. Localhost/127.0.0.1 dev pages automatically target the FastAPI dev server on port 8000.
4. A non-HTTP origin (a Finder `file://` page or isolated file preview) is detected and reported with a clear instruction; use the localhost server below because browsers do not allow cross-origin API calls from `file://`.

```bash
# Bake an explicit API origin into the existing config file (no rebuild needed)
SMART_API_BASE_URL=https://api.example.com python3 scripts/generate_frontend_config.py
# Return to same-origin / local-dev behaviour
python3 scripts/generate_frontend_config.py --clear
```

No frontend file stores API keys or tokens. CORS allows the explicit localhost/127.0.0.1 development origins and never `null` or wildcard origins; production is restricted to the HTTPS origins in `ALLOWED_ORIGINS` and never uses credentials.

### Why Finder / `file://` behaves differently

Double-clicking `frontend/index.html` opens it with a `file://` (or isolated preview) origin, not `http://localhost:8080`. That changes three things:

- Relative `/api/*` URLs resolve to `file:///api/*` instead of the FastAPI server.
- `fetch()` from an opaque origin sends `Origin: null`; a production-safe CORS policy rejects it.
- Leaflet tiles, Nominatim geocoding, and `localStorage` behave per-origin; map tiles rely on a proper HTTP `Referer`, and sessions do not carry over between `file://` and `localhost`.

Use the local HTTP server below for full parity with the OpenCode preview. The dev-only fallback above keeps API calls reachable when a file is opened directly, but the HTTP server is the supported local mode.

### Run locally without OpenCode (recommended)

No browser is ever opened by a project script or launcher. Starting servers, opening Finder/OpenCode/Chrome, and running `scripts/start_local.sh` never launch Chrome or any browser. Open Chrome yourself and type the URL in the address bar to view the site.

```bash
# From the project root — starts backend + frontend, no browser
bash scripts/start_local.sh

# Double-click open_website.command (or start_website.command) — starts servers only
```

After the servers are ready, manually enter <http://127.0.0.1:8080/index.html> in Chrome.

Or run the two processes manually in separate terminals:

```bash
# Terminal 1 — backend
cd backend
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — frontend
cd frontend
python3 -m http.server 8080
```

Then open <http://127.0.0.1:8080/index.html> yourself. Press Ctrl-C in the terminal to stop the servers started by `start_local.sh`.

Stop servers started by the Finder launcher with:

```bash
./start_website.command stop
```

### 4. Create an admin account

For local development you can add your email to `ADMIN_EMAILS` in `backend/.env` before registering.
In production, public registration always creates a citizen; create the admin explicitly:

```bash
cd backend
ADMIN_PASSWORD='a-strong-password' .venv/bin/python -m app.scripts.create_admin \
  --email you@example.com --full-name 'City Admin'
```

If `ADMIN_PASSWORD` is not set, the command asks for the password with a hidden prompt.
Passwords are never accepted as command-line arguments. Restart the backend after changing `.env`.

---

## Project structure

```text
.
├── docs/                     # Implementation plan, API contract, municipal integration notes
├── frontend/
│   ├── index.html            # Homepage
│   ├── pages/                # map, report, login, register, localai, dashboard, admin
│   ├── scripts/
│   │   ├── core/             # api.js, session.js, i18n.js
│   │   ├── components/       # navbar.js, auth-nav.js
│   │   ├── ai/               # LocalAI chat UI + API client
│   │   ├── auth/             # login/register controller
│   │   ├── complaints/       # reporting controller
│   │   ├── dashboard/        # citizen + admin controllers
│   │   ├── gis/              # Leaflet controller + labelled demo dataset
│   │   └── municipal/        # read-only integration status badge
│   └── styles/               # tokens, base, home, map, report/forms, localai, dashboard, admin
└── backend/
    ├── app/
    │   ├── core/             # settings, JWT/password security
    │   ├── db/               # SQL models/session, Mongo + SQL complaint repositories
    │   ├── modules/          # auth, complaints, gis, ai, storage, admin, municipal
    │   ├── scripts/          # create_admin CLI
    │   └── main.py           # FastAPI app, CORS, static uploads, health
    └── tests/                # API tests
```

---

## API overview

| Group | Endpoints |
| --- | --- |
| Health | `GET /api/health` (alias `/health`), `GET /api/health/ready` (alias `/health/ready`), `GET /api/health/live` |
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `GET/PATCH /api/auth/me`, `POST /api/auth/logout` (revokes the presented JWT) |
| Complaints | `POST /api/complaints`, `POST /api/complaints/upload`, `GET /api/complaints`, `GET /api/complaints/mine`, `GET /api/complaints/{id}`, `GET /api/complaints/{id}/timeline` |
| GIS | `GET /api/gis/complaints`, `GET /api/gis/stats` |
| Municipal | `GET /api/municipal/status`, `GET /api/municipal/categories`, `POST /api/municipal/complaints/{id}/submit`, `POST /api/municipal/complaints/{id}/sync` (admin-only writes; authorization-gated) |
| AI | `POST /api/chat` (alias `/api/ai/chat`), `POST /api/ai/classify`, `POST /api/ai/duplicates`, `GET /api/ai/status` |
| Storage | `POST /api/storage/upload` |
| Admin | `GET /api/admin/stats` (includes pending/resolved/by-category/recent), `GET /api/admin/recent`, `GET /api/admin/complaints`, `POST /api/admin/complaints/{id}/verify`, `PATCH /api/admin/complaints/{id}/status`, `PATCH /api/admin/complaints/{id}/priority`, `GET /api/admin/users`, `PATCH /api/admin/users/{id}/role`, `PATCH /api/admin/users/{id}/active` |

Canonical categories: `potholes`, `garbage`, `water_leakage`, `drainage`, `broken_streetlights`, `other_civic`. Canonical statuses: `submitted`, `under_review`, `verified` (legacy-compatible), `in_progress`, `resolved`, `rejected`. Errors always return `{"detail": "..."}`; validation errors add an `errors` array. Every response carries `X-Request-ID`.

Full request/response shapes are documented in `docs/IMPLEMENTATION_PLAN.md`.

---

## Demo data & privacy

- The map and dashboard include **synthetic** Bhopal complaints with `is_demo: true`, labelled `DEMO DATA` throughout the UI.
- No real citizen data is used as demo data.
- Gemini keys, JWT secrets and storage credentials are only read from `backend/.env`; `.env` is git-ignored and never returned by an API.
- Uploaded images are validated by extension and size (5 MB default, 4 files maximum).

---

## Production deployment

1. **Environment** — set `APP_ENV=production`, `DEBUG=false`, a strong random `JWT_SECRET_KEY` (32+ chars, supplied by a secret manager rather than relying on the local auto-generated value), a comma-separated HTTPS `ALLOWED_ORIGINS`, and the required `ALLOWED_HOSTS` allowlist. The app refuses to start in production when these are unsafe, and Swagger UI, ReDoc and OpenAPI publication are disabled (`/docs`, `/redoc` and `/openapi.json` return 404). Set the frontend origin with `SMART_API_BASE_URL=https://api.example.com python3 scripts/generate_frontend_config.py`, or serve the frontend and API from the same origin to use the default.
2. **Database** — use PostgreSQL in production: `SQL_DATABASE_URL=postgresql+asyncpg://user:password@host:5432/dbname` (plain `postgresql://` URLs are normalized automatically, including Neon's `sslmode`/`channel_binding` parameters). Production rejects SQLite and requires `RUN_DB_MIGRATIONS_ON_STARTUP=false`; run `cd backend && python -m app.scripts.migrate_db` once before starting workers. The existing versioned, idempotent migrations add missing indexes and create the logout revocation table without ever deleting or rewriting existing rows. SQLite remains the default for local development.
3. **Backup before changes** — `cd backend && .venv/bin/python -m app.scripts.backup_db --label pre-deploy` writes a verified, timestamped snapshot to `backend/backups/` (SQLite only; use `pg_dump` for PostgreSQL).
4. **Demo data** — set `SEED_DEMO_DATA=false` so synthetic Bhopal reports are not seeded into production.
5. **Media** — create a Supabase Storage bucket named `complaint-images` and set `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET`, and `SUPABASE_STORAGE_PUBLIC`. The server-side service-role key is required for uploads and deletes and must never reach the frontend; the anon key alone is not sufficient unless the bucket has unsafe public write policies. With `SUPABASE_STORAGE_PUBLIC=true` the backend returns stable public object URLs. With `SUPABASE_STORAGE_PUBLIC=false` it returns signed, expiring URLs and `GET /api/storage/url` mints a fresh one. Upload failures never fall back to local disk in production; local upload fallback is development-only. The legacy `CLOUD_STORAGE_*` S3/R2/MinIO settings remain for development only and are no longer part of production validation.
6. **Process** — run behind a TLS-terminating reverse proxy, e.g. `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2 --no-access-log`. Production requires `RATE_LIMIT_ENABLED=true` and `RATE_LIMIT_BACKEND=redis` (or `auto` with `REDIS_URL`) so limits are shared across workers; enable `TRUST_PROXY_HEADERS` only when the proxy is trusted. If Redis is unavailable, a bounded per-process limiter takes over and readiness reports `status=degraded` and `rate_limit_mode=memory_fallback`; this fallback is not shared across instances.
7. **Probes** — point platform health checks at `/health` (liveness) or `/health/ready` (verifies SQL and rate-limit availability; reports `status=degraded` and `rate_limit_mode=memory_fallback` when Redis is down). Render uses `/api/health` in the free-tier guide.
8. **Admin** — create accounts with `app.scripts.create_admin`; never grant admin by editing the database directly. All `/api/admin/*` routes require a verified JWT with the `admin` role.
9. **Secrets** — keep `backend/.env` out of version control. Frontend code contains no keys, and no API echoes secrets or stack traces.

### Production configuration checklist

| Setting | Required production value | Reason |
| --- | --- | --- |
| `APP_ENV` | `production` (or `prod`) | Enables startup guards, HSTS, trusted-host middleware and docs shutdown. The default is `development`. |
| `JWT_SECRET_KEY` | A strong random secret injected from a secret manager | Never reuse the local auto-generated value or the placeholder in `.env.example`. Startup rejects missing, placeholder, and short values. |
| `RATE_LIMIT_ENABLED`, `RATE_LIMIT_BACKEND`, `REDIS_URL` | `true`, `redis` (or `auto` with `REDIS_URL`) | Redis is shared across workers; `memory` cannot be selected as the production backend. On a Redis outage, a bounded in-process fallback enforces limits and readiness reports degraded mode. |
| `ALLOWED_ORIGINS` | Comma-separated trusted HTTPS origins only | No wildcard and no automatic localhost origins in production. |
| `ALLOWED_HOSTS` | Explicit hostnames serving the API | Host-header allowlisting is enabled only in production; required when proxy headers are trusted. |
| `TRUST_PROXY_HEADERS` | `true` only behind a trusted TLS proxy/load balancer, otherwise `false` | Prevents clients from spoofing `X-Forwarded-For` and bypassing rate limits. The container entrypoint requires a real `FORWARDED_ALLOW_IPS` when this is true. |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET` | Real Supabase project URL, server-side service-role secret, and `complaint-images` bucket | Production requires Supabase Storage. The anon key is not sufficient for server-side uploads/deletes; local uploads are development-only. |

Startup refuses to run with an unsafe combination of these settings. Do not copy a development `.env` into production and do not invent credentials; obtain every secret from the deployment secret manager. For the prepared ₹0 stack (Cloudflare Pages + Render Free + Neon + Upstash + Supabase Storage), see `docs/FREE_TIER_DEPLOYMENT.md` and `deploy/free-tier.env.example`.

---

## Verification checklist (run locally)

1. `GET /api/health` reports `status: ok` and the active complaint store.
2. Register a citizen, log in, submit a complaint with a GPS pin and photo, note the tracking ID.
3. Check that the new complaint appears on the map as a **LIVE** marker.
4. Ask LocalAI about a pothole in Hindi and English; the response tag shows `Gemini AI` or `Local NLP`.
5. Log in as admin, verify the complaint, set priority to high, move it to in progress, then resolved; check the citizen timeline.
6. Resize to tablet and mobile widths; check navigation drawer, tables and forms.

### Automated checks

```bash
# Static checks: Python syntax, frontend asset/i18n references, secret scan
bash backend/tests/run_checks.sh

# Boot a temporary backend and run the smoke suite (adds no permanent admin)
bash backend/tests/run_checks.sh --server

# Live API smoke tests against an already-running backend
cd backend && .venv/bin/python tests/smoke_test.py

# Include admin endpoint checks
ADMIN_TEST_EMAIL=you@example.com ADMIN_TEST_PASSWORD='your-password' \
  .venv/bin/python tests/smoke_test.py

# Isolated Gemini-failure fallback, security header, error and rate-limit tests
bash backend/tests/run_checks.sh --fallback
```

See `docs/IMPLEMENTATION_PLAN.md` for the complete development checklist, API contract and verification results.
