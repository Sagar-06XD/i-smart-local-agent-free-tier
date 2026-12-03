"""
Application configuration for AI SMART LOCAL AGENT.

All secrets are read from backend/.env. Nothing in this module logs or prints
secret values. Missing non-secret settings receive safe development defaults;
a missing JWT secret is generated once and persisted to backend/.env locally.
Production never auto-generates or repairs a JWT secret: it must be supplied
explicitly from a secret manager or startup validation fails.
"""

import os
import secrets
from pathlib import Path
from typing import List, Optional
from urllib.parse import parse_qsl, unquote, urlencode, urlparse, urlsplit, urlunsplit

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = BACKEND_DIR / ".env"

# Placeholder values that must never be treated as real credentials.
_PLACEHOLDER_VALUES = {
    "",
    "changeme",
    "replace-me",
    "your-gemini-api-key",
    "replace-with-a-strong-random-secret-key",
    "your-storage-access-key",
    "your-storage-secret-key",
    "your-supabase-url",
    "your-supabase-anon-key",
    "your-supabase-service-role-key",
}


def _read_env_text() -> str:
    try:
        return ENV_PATH.read_text(encoding="utf-8")
    except OSError:
        return ""


def _is_production_env(text: str = "") -> bool:
    """Detect production from the process environment or the .env file text."""
    value = (os.getenv("APP_ENV") or "").strip().lower()
    if not value:
        for line in text.splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                key, raw = stripped.split("=", 1)
                if key.strip() == "APP_ENV":
                    value = raw.strip().strip('"\'')
                    break
    return value in ("production", "prod")


def _env_has_key(text: str, key: str) -> bool:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            if stripped.split("=", 1)[0].strip() == key:
                return True
    return False


def _replace_placeholder_secret(text: str) -> str:
    """Replace a copied placeholder JWT secret with a generated one, in place."""
    lines = text.splitlines()
    replaced = False
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        if key.strip() == "JWT_SECRET_KEY" and value.strip().strip('"\'') in _PLACEHOLDER_VALUES:
            lines[index] = "JWT_SECRET_KEY=" + secrets.token_urlsafe(48)
            replaced = True
            break
    return "\n".join(lines) + ("\n" if replaced or text.endswith("\n") else "") if replaced else text


def _ensure_env_defaults() -> None:
    """Append only missing keys to backend/.env; never overwrite real user values.

    In production this function is a no-op: secrets must be injected explicitly
    and startup validation must be able to see a missing/placeholder value.
    """
    text = _read_env_text()
    if _is_production_env(text):
        return
    sanitized = _replace_placeholder_secret(text)
    if sanitized != text:
        try:
            ENV_PATH.write_text(sanitized, encoding="utf-8")
        except OSError:
            pass
        text = sanitized
    defaults = {
        "APP_NAME": "AI Smart Local Agent",
        "APP_ENV": "development",
        "DEBUG": "true",
        "SQL_DATABASE_URL": "sqlite+aiosqlite:///" + str(BACKEND_DIR / "local_agent.db"),
        "MONGODB_URI": "",
        "MONGODB_DB_NAME": "ai_smart_local_agent",
        "JWT_ALGORITHM": "HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES": "1440",
        "JWT_SECRET_KEY": secrets.token_urlsafe(48),
        "GEMINI_MODEL": "gemini-2.5-flash",
        "EMBEDDING_MODEL_NAME": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        "SIMILARITY_THRESHOLD": "0.78",
        "CLOUD_STORAGE_PROVIDER": "local",
        "CLOUD_STORAGE_BUCKET": "",
        "CLOUD_STORAGE_REGION": "ap-south-1",
        "CLOUD_STORAGE_ENDPOINT_URL": "",
        "CLOUD_STORAGE_PUBLIC_BASE_URL": "",
        "CLOUD_STORAGE_ACCESS_KEY": "",
        "CLOUD_STORAGE_SECRET_KEY": "",
        "SUPABASE_URL": "",
        "SUPABASE_ANON_KEY": "",
        "SUPABASE_SERVICE_ROLE_KEY": "",
        "SUPABASE_STORAGE_BUCKET": "complaint-images",
        "SUPABASE_STORAGE_PUBLIC": "true",
        "SUPABASE_STORAGE_SIGNED_URL_TTL_SECONDS": "3600",
        "DEFAULT_CITY": "Bhopal",
        "DEFAULT_MAP_LAT": "23.2599",
        "DEFAULT_MAP_LNG": "77.4126",
        "DEFAULT_MAP_ZOOM": "13",
        "ADMIN_EMAILS": "",
        "SEED_DEMO_DATA": "true",
        "MAX_UPLOAD_MB": "5",
        "LOG_LEVEL": "INFO",
        "RATE_LIMIT_ENABLED": "true",
        "RATE_LIMIT_BACKEND": "auto",
        "REDIS_URL": "",
        "TRUST_PROXY_HEADERS": "false",
        "AUTH_RATE_LIMIT_PER_MINUTE": "20",
        "CHAT_RATE_LIMIT_PER_MINUTE": "40",
        "UPLOAD_RATE_LIMIT_PER_MINUTE": "30",
        "RUN_DB_MIGRATIONS_ON_STARTUP": "true",
        "ALLOWED_HOSTS": "",
        "MUNICIPAL_INTEGRATION_ENABLED": "false",
        "MUNICIPAL_AUTHORIZATION_CONFIRMED": "false",
        "MUNICIPAL_ADAPTER": "disabled",
        "MUNICIPAL_API_BASE_URL": "",
        "MUNICIPAL_API_TOKEN": "",
        "MUNICIPAL_TIMEOUT_SECONDS": "10",
    }
    missing = [(key, value) for key, value in defaults.items() if not _env_has_key(text, key)]
    if not missing:
        return
    try:
        with ENV_PATH.open("a", encoding="utf-8") as handle:
            if text and not text.endswith("\n"):
                handle.write("\n")
            handle.write("\n# Added automatically by AI SMART LOCAL AGENT (safe local defaults)\n")
            for key, value in missing:
                handle.write("{}={}\n".format(key, value))
    except OSError:
        # Read-only filesystem: settings fall back to in-memory defaults.
        pass


_ensure_env_defaults()
load_dotenv(dotenv_path=ENV_PATH, override=False)


def _clean(key: str, default: str = "") -> str:
    return (os.getenv(key, default) or "").strip()


def _is_real(value: str) -> bool:
    return value.strip().lower() not in _PLACEHOLDER_VALUES


def _is_configured(value: str) -> bool:
    """Reject empty values and documentation markers such as ``REPLACE_WITH_*``.

    The exact-string placeholder set above is intentionally narrow. Supabase
    settings are a required production dependency, so they also reject the
    ``replace_with``/``your-`` documentation markers used by the examples.
    """
    text = (value or "").strip()
    lowered = text.lower()
    return (
        _is_real(text)
        and "replace_with" not in lowered
        and "replace-with" not in lowered
        and not lowered.startswith("your-")
    )


def _float(key: str, default: float) -> float:
    try:
        return float(_clean(key, str(default)))
    except ValueError:
        return default


def _int(key: str, default: int) -> int:
    try:
        return int(_clean(key, str(default)))
    except ValueError:
        return default


def _bool(key: str, default: bool) -> bool:
    value = _clean(key, str(default)).lower()
    return value in ("1", "true", "yes", "on")


def _csv(key: str) -> List[str]:
    return [item.strip() for item in _clean(key).split(",") if item.strip()]


def sqlite_file_path(url: str, base_dir: Path = BACKEND_DIR) -> Optional[Path]:
    """Resolve a SQLAlchemy SQLite URL to an existing file path.

    SQLAlchemy treats ``sqlite:///name.db`` as relative and
    ``sqlite:////abs/name.db`` as absolute. Both forms are handled here without
    ever returning a path for in-memory databases.
    """
    if not url.startswith("sqlite"):
        return None
    raw = unquote(urlparse(url).path)
    if not raw:
        return None
    if raw.startswith("//"):
        raw = raw[1:]  # Four slashes in the URL mean an absolute filesystem path.
    elif raw.startswith("/"):
        raw = raw.lstrip("/")  # Three slashes mean a path relative to the cwd.
    if not raw or raw.endswith(":memory:"):
        return None
    candidate = Path(raw)
    if candidate.is_absolute():
        return candidate if candidate.is_file() else None
    for base in (Path.cwd(), base_dir):
        resolved = (base / candidate).resolve()
        if resolved.is_file():
            return resolved
    return None


def normalize_sql_database_url(raw: str) -> str:
    """Normalize a SQLAlchemy URL for the async ``asyncpg`` driver.

    SQLAlchemy passes URL query parameters to ``asyncpg.connect`` as keyword
    arguments. Managed PostgreSQL providers commonly hand out libpq-style URLs
    such as ``...?sslmode=require&channel_binding=require``; asyncpg accepts
    neither ``sslmode`` nor ``channel_binding`` as keyword arguments. This
    rewrites only those parameters:

    * ``sslmode=<mode>`` becomes ``ssl=<mode>``, preserving the requested TLS
      mode instead of silently weakening it.
    * ``channel_binding`` is removed. It is a libpq SCRAM option with no
      asyncpg equivalent; TLS remains required by the ``ssl`` mode above.

    Prepared statements are left at SQLAlchemy's default cache size. Neon's
    PgBouncer pooler supports protocol-level prepared statements, and setting
    the cache to zero would create a new statement name per query instead of
    disabling preparation.

    Non-PostgreSQL URLs and plain non-async URLs are otherwise untouched.
    """
    value = (raw or "").strip()
    if not value:
        return value
    if value.startswith("postgres://"):
        value = "postgresql+asyncpg://" + value[len("postgres://") :]
    elif value.startswith("postgresql://"):
        value = "postgresql+asyncpg://" + value[len("postgresql://") :]
    if not value.startswith("postgresql+asyncpg://"):
        return value

    parts = urlsplit(value)
    normalized = []
    seen = set()
    for key, item in parse_qsl(parts.query, keep_blank_values=True):
        if key == "channel_binding":
            continue
        target = "ssl" if key == "sslmode" else key
        if target == "ssl" and target in seen:
            continue
        normalized.append((target, item))
        seen.add(target)

    query = urlencode(normalized, doseq=False)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


class Settings:
    """Centralized runtime settings; no secret is ever returned by the API."""

    def __init__(self) -> None:
        self.app_name: str = _clean("APP_NAME", "AI Smart Local Agent API")
        self.app_env: str = _clean("APP_ENV", "development")
        # Kept as the requested value so production validation can flag unsafe
        # DEBUG=true. FastAPI itself is always constructed with debug=False.
        self.debug: bool = _bool("DEBUG", True)
        self.api_v1_prefix: str = _clean("API_V1_PREFIX", "/api")
        self.log_level: str = _clean("LOG_LEVEL", "INFO").upper() or "INFO"
        self.allowed_hosts: List[str] = _csv("ALLOWED_HOSTS")

        if self.is_production:
            # Production never falls back to permissive development origins.
            self.allowed_origins: List[str] = _csv("ALLOWED_ORIGINS")
        else:
            self.allowed_origins = _csv("ALLOWED_ORIGINS") or [
                "http://localhost:8080",
                "http://127.0.0.1:8080",
                "http://localhost:5500",
                "http://127.0.0.1:5500",
                "http://localhost:3000",
                "http://localhost:8000",
                "http://127.0.0.1:8000",
            ]

        raw_sql_url = _clean(
            "SQL_DATABASE_URL", "sqlite+aiosqlite:///" + str(BACKEND_DIR / "local_agent.db")
        )
        # SQLAlchemy async PostgreSQL requires the asyncpg driver. Managed
        # providers also need libpq-only query parameters rewritten for asyncpg.
        self.sql_database_url: str = normalize_sql_database_url(raw_sql_url)
        self.mongodb_uri: str = _clean("MONGODB_URI")
        self.mongodb_db_name: str = _clean("MONGODB_DB_NAME", "ai_smart_local_agent")
        self.mongodb_enabled: bool = bool(self.mongodb_uri) and _is_real(self.mongodb_uri)

        # Local development may self-generate a secret. Production must never
        # do so: validation has to reject a missing secret instead of silently
        # creating a per-process key that changes on every restart.
        self.jwt_secret_key: str = _clean("JWT_SECRET_KEY")
        if not self.is_production and not self.jwt_secret_key:
            self.jwt_secret_key = secrets.token_urlsafe(48)
        self.jwt_algorithm: str = _clean("JWT_ALGORITHM", "HS256")
        self.access_token_expire_minutes: int = _int("ACCESS_TOKEN_EXPIRE_MINUTES", 1440)
        self.admin_emails: List[str] = [email.lower() for email in _csv("ADMIN_EMAILS")]

        self.gemini_api_key: str = _clean("GEMINI_API_KEY")
        self.gemini_model: str = _clean("GEMINI_MODEL", "gemini-2.5-flash") or "gemini-2.5-flash"

        self.embedding_model_name: str = _clean(
            "EMBEDDING_MODEL_NAME",
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        )
        self.similarity_threshold: float = _float("SIMILARITY_THRESHOLD", 0.78)

        self.storage_provider: str = _clean("CLOUD_STORAGE_PROVIDER", "local").lower()
        self.storage_bucket: str = _clean("CLOUD_STORAGE_BUCKET")
        self.storage_region: str = _clean("CLOUD_STORAGE_REGION", "ap-south-1")
        self.storage_endpoint_url: str = _clean("CLOUD_STORAGE_ENDPOINT_URL")
        self.storage_public_base_url: str = _clean("CLOUD_STORAGE_PUBLIC_BASE_URL")
        self.storage_access_key: str = _clean("CLOUD_STORAGE_ACCESS_KEY")
        self.storage_secret_key: str = _clean("CLOUD_STORAGE_SECRET_KEY")

        # Supabase Storage is the production image backend. The project URL and
        # the server-side secret key are read only from the process environment;
        # SUPABASE_ANON_KEY is kept for client/future use and is never sufficient
        # for trusted server-side writes or deletes on its own.
        self.supabase_url: str = _clean("SUPABASE_URL").rstrip("/")
        self.supabase_anon_key: str = _clean("SUPABASE_ANON_KEY")
        self.supabase_service_role_key: str = _clean("SUPABASE_SERVICE_ROLE_KEY")
        self.supabase_storage_bucket: str = (
            _clean("SUPABASE_STORAGE_BUCKET", "complaint-images") or "complaint-images"
        )
        self.supabase_storage_public: bool = _bool("SUPABASE_STORAGE_PUBLIC", True)
        self.supabase_signed_url_ttl_seconds: int = max(
            60, _int("SUPABASE_STORAGE_SIGNED_URL_TTL_SECONDS", 3600)
        )
        # Server-side storage operations use the service-role key when present.
        # The anon key is only a development fallback for permissive buckets.
        # ``supabase_storage_key`` is derived in the property below so tests and
        # runtime environment changes are reflected without re-instantiation.

        self.upload_dir: Path = BACKEND_DIR / "uploads"
        self.max_upload_bytes: int = _int("MAX_UPLOAD_MB", 5) * 1024 * 1024
        self.allowed_image_extensions = {".jpg", ".jpeg", ".png", ".webp"}

        self.default_city: str = _clean("DEFAULT_CITY", "Bhopal") or "Bhopal"
        self.default_lat: float = _float("DEFAULT_MAP_LAT", 23.2599)
        self.default_lng: float = _float("DEFAULT_MAP_LNG", 77.4126)
        self.default_zoom: int = _int("DEFAULT_MAP_ZOOM", 13)
        self.seed_demo_data: bool = _bool("SEED_DEMO_DATA", True)
        # Local development keeps the historical startup-migration behavior.
        # Production must run schema migrations as a separate one-off step.
        self.run_migrations_on_startup: bool = _bool(
            "RUN_DB_MIGRATIONS_ON_STARTUP", not self.is_production
        )

        self.rate_limit_enabled: bool = _bool("RATE_LIMIT_ENABLED", True)
        self.rate_limit_backend: str = _clean("RATE_LIMIT_BACKEND", "auto").lower()
        self.redis_url: str = _clean("REDIS_URL")
        self.trust_proxy_headers: bool = _bool("TRUST_PROXY_HEADERS", False)
        self.auth_rate_limit: int = max(1, _int("AUTH_RATE_LIMIT_PER_MINUTE", 20))
        self.chat_rate_limit: int = max(1, _int("CHAT_RATE_LIMIT_PER_MINUTE", 40))
        self.upload_rate_limit: int = max(1, _int("UPLOAD_RATE_LIMIT_PER_MINUTE", 30))

        # Municipal integration is opt-in and never enabled without documented
        # authorization. No endpoint, token or department code is invented here.
        self.municipal_integration_enabled: bool = _bool("MUNICIPAL_INTEGRATION_ENABLED", False)
        self.municipal_authorization_confirmed: bool = _bool(
            "MUNICIPAL_AUTHORIZATION_CONFIRMED", False
        )
        self.municipal_adapter: str = _clean("MUNICIPAL_ADAPTER", "disabled").lower() or "disabled"
        self.municipal_api_base_url: str = _clean("MUNICIPAL_API_BASE_URL")
        self.municipal_api_token: str = _clean("MUNICIPAL_API_TOKEN")
        self.municipal_timeout_seconds: float = _float("MUNICIPAL_TIMEOUT_SECONDS", 10.0)

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() in ("production", "prod")

    @property
    def allow_localhost_cors(self) -> bool:
        """Localhost origin regex must never be enabled in production."""
        return not self.is_production

    @property
    def has_valid_gemini_key(self) -> bool:
        return _is_real(self.gemini_api_key) and len(self.gemini_api_key) >= 20

    @property
    def cloud_storage_enabled(self) -> bool:
        """Legacy S3-compatible storage (development/backward compatibility)."""
        return (
            self.storage_provider in ("s3", "r2", "minio")
            and bool(self.storage_bucket)
            and _is_real(self.storage_access_key)
            and _is_real(self.storage_secret_key)
        )

    @property
    def supabase_storage_enabled(self) -> bool:
        """True when Supabase Storage can be used for server-side operations."""
        return (
            _is_configured(self.supabase_url)
            and bool(self.supabase_storage_bucket)
            and _is_configured(self.supabase_storage_key)
        )

    @property
    def supabase_storage_key(self) -> str:
        """Prefer the service-role key; fall back to the anon key."""
        return self.supabase_service_role_key or self.supabase_anon_key


settings = Settings()


def validate_database_settings(runtime_settings: "Settings") -> List[str]:
    """Return unsafe production database settings (never includes secret values).

    The one-off migration CLI uses this narrow validator so it does not require
    unrelated application secrets (JWT, CORS, Redis, storage) to be present.
    Application startup still uses ``validate_production_settings``.
    """
    problems: List[str] = []
    if not runtime_settings.is_production:
        return problems
    sql_url = str(getattr(runtime_settings, "sql_database_url", "") or "").strip()
    if not sql_url or not sql_url.startswith("postgresql+asyncpg://"):
        problems.append(
            "SQL_DATABASE_URL must be a managed PostgreSQL async URL; "
            "SQLite is not allowed in production"
        )
    if bool(getattr(runtime_settings, "run_migrations_on_startup", False)):
        problems.append(
            "RUN_DB_MIGRATIONS_ON_STARTUP must be false in production; "
            "run schema migrations as a separate one-off step"
        )
    return problems


def validate_production_settings(runtime_settings: "Settings") -> List[str]:
    """Return a list of unsafe production settings (never includes secret values)."""
    problems: List[str] = validate_database_settings(runtime_settings)
    if not runtime_settings.is_production:
        return problems
    if not _is_real(runtime_settings.jwt_secret_key) or len(runtime_settings.jwt_secret_key) < 32:
        problems.append(
            "JWT_SECRET_KEY must be explicitly injected from a secret manager "
            "(real secret, at least 32 characters)"
        )
    if not runtime_settings.allowed_origins:
        problems.append("ALLOWED_ORIGINS must list trusted HTTPS origins in production")
    elif any(
        origin == "null" or not origin.lower().startswith("https://")
        for origin in runtime_settings.allowed_origins
    ):
        problems.append("ALLOWED_ORIGINS must contain only trusted HTTPS origins in production")
    if runtime_settings.debug:
        problems.append("DEBUG must be disabled in production")
    if runtime_settings.access_token_expire_minutes > 1440:
        problems.append("ACCESS_TOKEN_EXPIRE_MINUTES should be at most 1440")
    if not runtime_settings.allowed_hosts:
        problems.append("ALLOWED_HOSTS must list trusted host names in production")
    if bool(getattr(runtime_settings, "seed_demo_data", False)):
        problems.append("SEED_DEMO_DATA must be false in production")
    if not getattr(runtime_settings, "rate_limit_enabled", True):
        problems.append("RATE_LIMIT_ENABLED must be true in production")
    if runtime_settings.rate_limit_enabled:
        if runtime_settings.rate_limit_backend not in ("auto", "redis", "memory"):
            problems.append("RATE_LIMIT_BACKEND must be auto, redis, or memory")
        if runtime_settings.rate_limit_backend == "memory":
            problems.append(
                "RATE_LIMIT_BACKEND=memory is not shared; use redis with REDIS_URL in production"
            )
        if (
            runtime_settings.rate_limit_backend in ("auto", "redis")
            and not runtime_settings.redis_url
        ):
            problems.append("REDIS_URL is required for shared rate limiting in production")
        if runtime_settings.trust_proxy_headers and not runtime_settings.allowed_hosts:
            problems.append("TRUST_PROXY_HEADERS requires ALLOWED_HOSTS in production")
    # Image storage is Supabase Storage in production. The legacy S3/R2/MinIO
    # settings remain available for local development, but they are no longer
    # part of the production contract and must not be required to boot.
    supabase_configured = bool(
        getattr(runtime_settings, "supabase_storage_enabled", False)
    )
    if not supabase_configured:
        problems.append(
            "Supabase Storage is required in production: set SUPABASE_URL, "
            "SUPABASE_SERVICE_ROLE_KEY and SUPABASE_STORAGE_BUCKET"
        )
    else:
        supabase_url = str(
            getattr(runtime_settings, "supabase_url", "") or ""
        ).strip()
        if not supabase_url.lower().startswith("https://") or not _is_configured(
            supabase_url
        ):
            problems.append(
                "SUPABASE_URL must be a real https:// project URL in production"
            )
        service_role_key = str(
            getattr(runtime_settings, "supabase_service_role_key", "") or ""
        )
        if not _is_configured(service_role_key):
            problems.append(
                "SUPABASE_SERVICE_ROLE_KEY must be a real server-side secret in "
                "production; the anon key is not sufficient for uploads and deletes"
            )
    # ``getattr`` keeps this validator compatible with lightweight test stubs
    # that model only the settings relevant to their own checks.
    if bool(getattr(runtime_settings, "municipal_integration_enabled", False)):
        if not bool(getattr(runtime_settings, "municipal_authorization_confirmed", False)):
            problems.append(
                "MUNICIPAL_AUTHORIZATION_CONFIRMED must be true before municipal integration is enabled"
            )
        if str(getattr(runtime_settings, "municipal_adapter", "disabled")).strip().lower() in (
            "",
            "disabled",
            "mock",
        ):
            problems.append(
                "MUNICIPAL_ADAPTER must name an officially provided adapter, not disabled or mock"
            )
        if not getattr(runtime_settings, "municipal_api_base_url", ""):
            problems.append("MUNICIPAL_API_BASE_URL must be supplied by the municipality")
        if not getattr(runtime_settings, "municipal_api_token", ""):
            problems.append("MUNICIPAL_API_TOKEN must be supplied by the municipality")
    return problems
