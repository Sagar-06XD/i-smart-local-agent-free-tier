# AI Smart Local Agent — Development Checklist & API Contract

## 1. Inspection summary (baseline)

### Present and working
- **Design system**: `frontend/styles/tokens.css`, `base.css`, `home.css`, `map.css`, `localai.css`, `dashboard.css` — premium midnight/navy glassmorphism, responsive, EN/HI styling.
- **Homepage** (`frontend/index.html` + `scripts/pages/home.js`): hero, demo GIS preview, counters, features, LocalAI preview, CTA, footer, EN/HI toggle, mobile drawer.
- **GIS map** (`pages/map.html`, `scripts/gis/map.js`, `demo-complaints.js`): real Leaflet + OpenStreetMap, 10 clearly-labelled synthetic Bhopal markers, category/status filters, Nominatim city search with offline presets, click-to-pin, GPS button with explicit permission, popups.
- **LocalAI chat UI** (`pages/localai.html`, `scripts/ai/*.js`): full chat workspace, typing indicator, history, suggested prompts, clear chat, bilingual.
- **Citizen dashboard UI** (`pages/dashboard.html`, `scripts/dashboard/dashboard.js`): tabs, stats, charts, table, filters, timeline modal, profile/settings — all driven by hard-coded demo arrays.
- **Backend skeleton** (`backend/app/main.py`, `core/config.py`, `modules/ai/*`): FastAPI app, CORS, health endpoint, Gemini chat via `google-genai` reading key from `backend/.env`.
- `.env.example`, `.gitignore` (excludes `.env`), `README.md`.

### Incomplete / broken
- `pages/report.html` and `pages/login.html` are **placeholders** — no reporting or auth.
- No admin page, no registration, no dashboard API integration, no map API integration.
- Auth modules, complaints, GIS, storage, db directories are **empty**.
- `/api/chat` fails (503/502) when Gemini is unavailable — **no local NLP fallback**.
- CORS only allows GET/POST/OPTIONS and only `Content-Type` header → JWT `Authorization` header and PATCH/PUT/DELETE would fail from the browser.
- `core/config.py` contains a stale hard-coded key-looking constant (security risk) → must be removed; keys must come only from `.env`.
- `.env.example` default map coordinates point to Delhi, not the required default city Bhopal.
- `backend/.env` exists but only has Gemini settings; JWT/DB/storage settings are missing.
- Local venv lacks SQLAlchemy, aiosqlite, motor, PyJWT, bcrypt, python-multipart, boto3. MongoDB server is not installed locally → app must degrade gracefully.
- Python was 3.9 (original local venv 3.9.6, now EOL) → no `X | Y` union annotations without `from __future__ import annotations`; use `typing.Optional` etc. The 3.9 constraints snapshot is legacy-only and has known vulnerabilities; Python 3.11+ is now the minimum supported deployment runtime, with the tested version set pinned in `backend/constraints-python3.11.txt`.

## 2. Fixed stack (unchanged)
HTML/CSS/Vanilla JS · Python/FastAPI · MongoDB + SQL · OpenStreetMap/Leaflet · NLP + Sentence Transformers · Gemini with local fallback · Cloud storage (S3-compatible, local fallback) · JWT auth.

## 3. Architecture decision
- **SQL (SQLite by default, configurable via `SQL_DATABASE_URL`)**: users, auth, notification prefs, audit log, and a complaint fallback store.
- **MongoDB (optional, via `MONGODB_URI`)**: complaint documents with geospatial index. Selected at startup when reachable; otherwise the SQL complaint store is used. Only **one** complaint store is active at a time (no duplicate writes).
- **Media**: S3-compatible cloud storage when credentials are configured; otherwise validated local filesystem uploads under `backend/uploads`, served at `/uploads`.
- **AI**: Gemini first; automatic local bilingual NLP fallback (keyword/intent engine, optional Sentence Transformers semantic similarity when the package is available).
- **Demo data**: 10 synthetic Bhopal complaints seeded with `is_demo: true` when the store is empty; never real citizen data; labelled in UI.

## 4. Canonical enums
- `category`: `potholes`, `garbage`, `water_leakage`, `drainage`, `broken_streetlights`, `other_civic`
- `status`: `submitted`, `under_review`, `verified` (kept for backward compatibility), `in_progress`, `resolved`, `rejected`
- `priority`: `low`, `medium`, `high`, `urgent`
- `role`: `citizen`, `admin`
- Map filter `reported` matches `submitted` + `under_review` + `verified`.

## 5. API contract (base URL `http://127.0.0.1:8000`)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/api/health` (alias `/health`) | public | `{status, version, environment, gemini_configured, model, mongo_connected, complaint_store, default_city, municipal_integration}` |
| GET | `/api/health/ready` (alias `/health/ready`) | public | SQL readiness; `503` when the database cannot be reached |
| GET | `/api/health/live` | public | liveness only |
| POST | `/api/auth/register` | public | `{email,password,full_name,phone?,city?,ward?}` → `{access_token,token_type,user}` |
| POST | `/api/auth/login` | public | `{email,password}` → `{access_token,token_type,user}` |
| GET | `/api/auth/me` | Bearer | current user |
| PATCH | `/api/auth/me` | Bearer | `{full_name?,phone?,ward?,notify_email?,notify_sms?,ai_assist?}` |
| POST | `/api/auth/logout` | public/Bearer | revokes the presented JWT server-side and returns acknowledgement |
| POST | `/api/complaints` | Bearer | JSON complaint create |
| POST | `/api/complaints/upload` | Bearer | multipart complaint create with `images` files |
| GET | `/api/complaints` | public | filters: `category,status,city,q,skip,limit` → `{items,total}` |
| GET | `/api/complaints/mine` | Bearer | current user's complaints → `{items,total}` |
| GET | `/api/complaints/{id}` | public | complaint detail |
| GET | `/api/complaints/{id}/timeline` | public | `{items:[{status,note,at,by}]}` |
| GET | `/api/gis/complaints` | public | filters: `category,status,city,bbox` → GeoJSON `FeatureCollection` |
| GET | `/api/gis/stats` | public | `{total,by_category,by_status,city}` |
| GET | `/api/municipal/status` | public | `{status,label,description,enabled,authorization_confirmed,adapter,official_adapter_available}` |
| GET | `/api/municipal/categories` | public | six BMC-ready categories with `internal_category` and internal department routes |
| POST | `/api/municipal/complaints/{id}/submit` | admin | authorization-gated adapter submission; records external reference ID |
| POST | `/api/municipal/complaints/{id}/sync` | admin | authorization-gated status synchronisation |
| POST | `/api/ai/chat` (alias `/api/chat`) | public | `{message,lang,history}` → `{reply,model,source,lang,category?,confidence?,actions?}` |
| POST | `/api/ai/classify` | public | `{text}` → `{category,confidence,source}` |
| POST | `/api/ai/duplicates` | public | `{title,description,lat,lng,radius_m?}` → `{matches:[{id,score,...}]}` |
| GET | `/api/ai/status` | public | `{gemini,local_nlp,sentence_transformers,model}` |
| POST | `/api/storage/upload` | Bearer | multipart `files` → `{urls:[...]}` |
| GET | `/api/admin/stats` | admin | `{total,pending,resolved,rejected,by_category,by_status,by_priority,by_city,recent_complaints,demo_count,real_count,store}` |
| GET | `/api/admin/recent` | admin | recent complaints feed |
| GET | `/api/admin/complaints` | admin | all complaints with filters |
| POST | `/api/admin/complaints/{id}/verify` | admin | → complaint |
| PATCH | `/api/admin/complaints/{id}/status` | admin | `{status,note?}` → complaint |
| PATCH | `/api/admin/complaints/{id}/priority` | admin | `{priority}` → complaint |
| GET | `/api/admin/users` | admin | `{items,total}` — password hashes never selected |
| PATCH | `/api/admin/users/{id}/role` | admin | `{role}`; self-demotion refused |
| PATCH | `/api/admin/users/{id}/active` | admin | `{is_active}`; self-deactivation refused |

Complaint JSON shape:
```
{id, title, description, category, status, priority, lat, lng, address, city,
 images:[url], owner_id, owner_name, is_demo, created_at, updated_at,
 timeline:[{status,note,at,by}], nlp:{category,confidence,source}, duplicate_of?,
 municipal_reference_id?, municipal_status?, municipal_department?, municipal_category?,
 municipal_last_synced_at?, municipal_last_error?}
```
User shape: `{id,email,full_name,phone,city,ward,role,is_active,created_at,prefs:{...}}`

Errors: consistent `{"detail": "..."}` with 400/401/403/404/413/422/429/503 as appropriate; validation adds `errors:[{field,message}]`, unhandled exceptions add `request_id` and never leak tracebacks. Every response includes `X-Request-ID` and conservative security headers; CORS is restricted to configured origins (no localhost regex in production). Per-process sliding-window rate limits cover auth (20/min), chat (40/min) and uploads (30/min) by default.

## 6. Frontend shared contracts
- `window.SMART_CONFIG` (from `scripts/core/config.js`, loaded before `api.js`/`session.js` on all 8 pages):
  `apiBaseUrl` and `filePreview`. API origin precedence: baked `SMART_API_BASE_URL` (via `scripts/generate_frontend_config.py`) → `<meta name="smart-api-base-url">` → same-origin in production → `http(s)://<localhost|127.0.0.1>:8000` for HTTP dev pages. A non-HTTP origin (`file://` or isolated file preview) is flagged as `filePreview`; no API request is sent and a visible English/Hindi instruction tells the user to run `bash scripts/start_local.sh` and open `http://127.0.0.1:8080/index.html`.
- `window.SmartAPI` (from `scripts/core/api.js`):
  `baseUrl`, `get(path, opts)`, `post(path, body, opts)`, `patch(path, body, opts)`, `del(path, opts)`, `upload(path, formData, opts)`, `request(path, {method, body, auth, ...})`, `ApiError`, `errorMessage(error)`.
  Automatically attaches `Authorization: Bearer <token>` when `auth` is true (default); exposes validation `errors` and `X-Request-ID` from `ApiError`.
- `window.SmartSession` (from `scripts/core/session.js`):
  `getToken()`, `setSession({access_token,user})`, `getUser()`, `isAuthenticated()`, `isAdmin()`, `validateSession()`, `requireValidSession()`, `logout()`, `requireAuth(redirectTo)`, `clearSession()`, `onAuthChange(cb)`.
  `logout()` calls `POST /api/auth/logout` to revoke the JWT server-side, then clears local state even if revocation fails. Locally expired JWTs are discarded without a pointless 401 request.
- Token key: `ai_smart_local_agent_token`; user key: `ai_smart_local_agent_user`.
- `scripts/components/auth-nav.js` updates `.auth-nav-slot` containers with Login/Register or Dashboard/Admin/Logout links; logout has a disabled/aria-busy loading state.
- Language keys are in `scripts/core/i18n.js` (344 EN + 344 HI); modules use `data-i18n` keys. EN/HI toggle and Gemini/local-fallback chat both respond in the selected language.
- CORS development origins are explicit (`http://localhost:8080`, `http://127.0.0.1:8080`, etc. via `ALLOWED_ORIGINS`/defaults); `null`, wildcard origins and credentials are never allowed. Production requires an explicit list of HTTPS origins.

## 7. Execution checklist
- [x] Inspect project, identify completed/incomplete/broken
- [x] Fix secrets/CORS/default city config; install dependencies; create `.env` defaults safely
- [x] Implement backend: config, security, SQL/Mongo repos, auth, complaints, GIS, AI fallback, storage, admin
- [x] Implement frontend core (`api.js`, `session.js`, `auth-nav.js`) and i18n keys
- [x] Implement report + auth pages and styles
- [x] Implement admin command center
- [x] Integrate dashboard with API
- [x] Integrate GIS map with API
- [x] Homepage city explorer + nav updates
- [x] Update README with real setup instructions
- [x] Run backend, test every endpoint, test chat Gemini + local fallback, test frontend flows, fix defects
- [x] Production hardening: config guards, CORS/Host restrictions, security headers, request IDs, consistent errors, per-process rate limits
- [x] Schema migrations (versioned/idempotent), extra complaint indexes, SQLite backup CLI, PostgreSQL URL support
- [x] Extended status workflow (`under_review`, `rejected`) with backward-compatible `verified`
- [x] Server-side JWT revocation on logout, admin user-management endpoints and audit entries
- [x] Expanded tests: RBAC, validation shape, persistence, logout revocation, AI fallback and rate limiting
- [x] Runtime API origin config, file:// detection/instruction, explicit localhost CORS, one-command local starter
- [x] Re-verified map tiles/markers/search, Gemini EN/HI chat, registration, complaint submission/tracking, admin data and OpenCode preview

## 8. Verification performed (2026-11-30)
- **Static**: `backend/tests/run_checks.sh` — Python compile, frontend asset/i18n validation (8 pages, 344 EN + 344 HI keys), config load order, no hardcoded frontend localhost API origins outside `config.js`, and secret scan (118 text files, `backend/.env` skipped) all pass.
- **API**: `backend/tests/smoke_test.py` with a synthetic admin account — **45/45** checks pass: health/readiness/version, register + duplicate/invalid registration, wrong password, profile update, RBAC denials, complaint create with `BPL-YYYYMMDD-XXXXXX` ID, detail/timeline/mine/list, direct SQLite persistence, GeoJSON + stats, chat EN/HI, classify, duplicates, AI status, admin stats/recent/queue/verify/priority/status (`under_review`, `in_progress`, `rejected`), user list/role/active management, inactive-token rejection and logout revocation.
- **AI fallback & security**: `backend/tests/test_fallback.py` on an isolated port with a throwaway database and invalid Gemini key — **11/11** checks pass: local EN/HI chat, local classify, hidden secrets in health, request IDs, security/CORS headers, consistent 404, and 429 after three auth attempts with correct CORS on the limited response.
- **Backend live**: `/api/health` and `/api/health/ready` return 200; `gemini_configured=true`, SQL complaint store active.
- **CORS**: `Origin: http://127.0.0.1:8080` receives `Access-Control-Allow-Origin: http://127.0.0.1:8080`; `Origin: null` and `https://evil.example.invalid` receive no ACAO; no wildcard origin and no `Access-Control-Allow-Credentials` header. Production config rejects `null`/HTTP origins in `ALLOWED_ORIGINS`.
- **Finder / file preview**: opening `frontend/index.html` through a `file://`/isolated preview origin shows the English/Hindi localhost banner, sets `SMART_CONFIG.filePreview=true`, returns the actionable `unsupported_origin` message from `SmartAPI`, and sends **zero** `/api/*` requests with zero console errors.
- **Browser**: all 8 pages opened over `http://127.0.0.1:8080` with zero console errors; `SmartAPI.baseUrl=http://127.0.0.1:8000`. The OpenCode HTTP preview and the local static server resolve identically. EN/HI toggle changes `Report Issue` → `शिकायत दर्ज करें` and back with zero console errors.
- **Map**: 15 OSM tiles loaded, 13 markers rendered, clicking a marker opens a popup with the labelled demo record; Nominatim city search for `Indore` returned HTTP 200 and the map updated with zero console errors.
- **AI**: Gemini-backed LocalAI returned successful English and Hindi responses (`POST /api/chat` 200); suggested prompts, typing indicator and bilingual rendering remain intact.
- **Registration / complaints / tracking**: synthetic user `local.test.20261130@example.invalid` registered through the UI and authenticated; report submission returned valid tracking IDs `BPL-20261129-E5A782` and `BPL-20261129-584F23`; dashboard track-by-ID displayed the correct title, category, date and `Submitted` status from `GET /api/complaints/{id}` (200).
- **Admin dashboard**: admin login redirected to `/pages/admin.html`; `/api/admin/stats` and `/api/admin/complaints?limit=200` both returned 200; loading/error states cleared, stat total was 13 and the queue rendered 13 real backend rows.
- **Migrations**: applied twice to a copy of the live SQLite DB and to a fresh DB — demo complaints and all user rows preserved; complaint indexes present; second run applied no versions. Backup CLI produced an integrity-checked snapshot; non-SQLite URLs exit with a safe message.
- **Production config**: with `APP_ENV=production` and empty `ALLOWED_ORIGINS`, startup fails safely. With a complete safe configuration (HTTPS origins, `ALLOWED_HOSTS`, Redis backend and `REDIS_URL`), `/docs`, `/redoc` and `/openapi.json` are disabled (404), HSTS and `X-Request-ID` are present, the CSP is applied to `/api/` responses, and untrusted origins receive no CORS header. If Redis is unavailable, protected requests use a bounded per-process limiter and readiness reports `status=degraded` and `rate_limit_mode=memory_fallback`.
- **Test data / cleanup**: synthetic `.invalid` accounts and complaints from the latest verification remain in `backend/local_agent.db`; all are clearly test-labelled and no real citizen data was used. Earlier verified backups remain in `backend/backups/`. No destructive cleanup was performed during this final pass.
- **Store**: MongoDB is not installed locally, so the SQL complaint store is active by default; no duplicate writes occur.
