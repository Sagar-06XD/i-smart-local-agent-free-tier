"""Static Phase 1 deployment configuration checks.

Run from the repository root: python3 backend/tests/test_staging_configuration.py

This test intentionally imports no application modules. It reads source and
configuration files only; it cannot connect to a database, start a server, make
a network request, or read backend/.env.
"""

import ast
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]

checks = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append(bool(condition))
    label = "[PASS] " if condition else "[FAIL] "
    print(label + name + ("" if condition else " — " + detail))


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def contains_all(text: str, needles, label: str) -> None:
    missing = [item for item in needles if item not in text]
    check(label, not missing, "missing: " + ", ".join(missing))


def env_values(text: str) -> dict:
    values = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"\'')
    return values


def test_python_syntax() -> None:
    for relative_path in (
        "backend/app/core/config.py",
        "backend/app/core/ratelimit.py",
        "backend/app/main.py",
        "backend/app/modules/storage/service.py",
        "backend/app/scripts/migrate_db.py",
        "backend/tests/test_staging_configuration.py",
        "backend/tests/test_phase1_1_fixes.py",
    ):
        text = read(relative_path)
        try:
            ast.parse(text, filename=relative_path)
            check("syntax OK: " + relative_path, True)
        except SyntaxError as exc:
            check("syntax OK: " + relative_path, False, str(exc))


def test_production_configuration_guards() -> None:
    config = read("backend/app/core/config.py")
    contains_all(
        config,
        (
            '"RUN_DB_MIGRATIONS_ON_STARTUP": "true"',
            "self.run_migrations_on_startup: bool = _bool(",
            '"RUN_DB_MIGRATIONS_ON_STARTUP", not self.is_production',
            "SQL_DATABASE_URL must be a managed PostgreSQL async URL",
            "SQLite is not allowed in production",
            "SEED_DEMO_DATA must be false in production",
            "RUN_DB_MIGRATIONS_ON_STARTUP must be false in production",
        ),
        "config adds and validates staging/production guards",
    )
    check(
        "config validator uses getattr defaults for lightweight test stubs",
        'getattr(runtime_settings, "sql_database_url", "")' in config
        and 'getattr(runtime_settings, "seed_demo_data", False)' in config
        and 'getattr(runtime_settings, "run_migrations_on_startup", False)' in config,
    )


def test_redis_readiness() -> None:
    ratelimit = read("backend/app/core/ratelimit.py")
    contains_all(
        ratelimit,
        (
            "async def ping(self) -> bool:",
            "await self._client.ping()",
            "async def check_rate_limit_backend() -> bool:",
            "rate_limit_backend_check_failed",
            "MAX_TRACKED_KEYS = 4096",
            "MAX_REQUESTS_PER_KEY = 100",
            "rate_limit_degraded backend=memory",
        ),
        "rate limiter exposes bounded Redis fallback and readiness",
    )
    main = read("backend/app/main.py")
    contains_all(
        main,
        (
            "from app.core.ratelimit import check_rate_limit_backend, rate_limiter",
            "rate_limit_ready = await check_rate_limit_backend()",
            '"rate_limit": rate_limit_ready',
            '"rate_limit_mode": rate_limit_mode',
            '"degraded"',
            "status_code=200 if ready else 503",
        ),
        "readiness endpoint includes Redis-backed rate-limit health",
    )


def test_upload_fallback_policy() -> None:
    storage = read("backend/app/modules/storage/service.py")
    contains_all(
        storage,
        (
            "if settings.supabase_storage_enabled:",
            "status.HTTP_503_SERVICE_UNAVAILABLE",
            '"Image storage is not configured for production uploads."',
            '"Image storage upload failed; refusing local fallback "',
        ),
        "production uploads fail closed instead of falling back to local disk",
    )
    check(
        "development local upload behavior is preserved",
        "return _save_local(name, content)" in storage,
    )


def test_migration_separation() -> None:
    main = read("backend/app/main.py")
    contains_all(
        main,
        (
            'if getattr(settings, "run_migrations_on_startup", False):',
            "await init_db()",
            "Production startup migrations are disabled",
        ),
        "app startup migrations are gated and disabled in production",
    )
    migrate = read("backend/app/scripts/migrate_db.py")
    contains_all(
        migrate,
        (
            "validate_database_settings(settings)",
            "await init_db()",
            "await engine.dispose()",
        ),
        "one-off migration command validates config before schema work",
    )
    starter = read("scripts/start_local.sh")
    check(
        "local starter runs the migration step before backend startup",
        "-m app.scripts.migrate_db" in starter,
    )
    entrypoint = read("deploy/docker-entrypoint.sh")
    serve_block = entrypoint.split("serve)", 1)[1].split("*)", 1)[0]
    check(
        "container serve command never runs migrations",
        "migrate_db" not in serve_block,
        serve_block[:200],
    )


def test_docker_artifacts() -> None:
    dockerfile = read("Dockerfile")
    contains_all(
        dockerfile,
        (
            "FROM python:3.11.18-slim",
            "-r requirements.txt -c constraints-python3.11.txt",
            "USER smartagent",
            'ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]',
            'CMD ["serve"]',
        ),
        "Dockerfile uses Python 3.11.18 and verified constraints",
    )
    dockerignore = read(".dockerignore")
    contains_all(
        dockerignore,
        (
            ".env.*",
            "*.db",
            "**/.venv",
            "**/uploads",
            "**/backups",
            ".git",
        ),
        ".dockerignore excludes secrets and local state",
    )


def test_staging_env_example() -> None:
    text = read("deploy/staging.env.example")
    values = env_values(text)
    expected = {
        "APP_ENV": "production",
        "DEBUG": "false",
        "RATE_LIMIT_BACKEND": "redis",
        "SEED_DEMO_DATA": "false",
        "RUN_DB_MIGRATIONS_ON_STARTUP": "false",
        "SUPABASE_STORAGE_BUCKET": "complaint-images",
        "TRUST_PROXY_HEADERS": "true",
    }
    wrong = {key: values.get(key) for key, expected_value in expected.items() if values.get(key) != expected_value}
    check("staging example uses safe non-secret defaults", not wrong, str(wrong))
    check(
        "staging example uses PostgreSQL only",
        values.get("SQL_DATABASE_URL", "").startswith("postgresql+asyncpg://")
        and "sqlite" not in text.lower(),
    )
    allowed_placeholders = {
        "replace-with-a-strong-random-secret-key",
        "your-gemini-api-key",
        "your-supabase-anon-key",
        "your-supabase-service-role-key",
    }
    secret_keys = (
        "JWT_SECRET_KEY",
        "GEMINI_API_KEY",
        "SUPABASE_ANON_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
    )
    leaked = [key for key in secret_keys if values.get(key) not in allowed_placeholders]
    check("staging example contains no real credentials", not leaked, ", ".join(leaked))


def test_nginx_configuration() -> None:
    nginx = read("deploy/nginx/staging.conf")
    contains_all(
        nginx,
        (
            "listen 443 ssl;",
            "return 301 https://$host$request_uri;",
            "ssl_certificate /etc/nginx/certs/fullchain.pem;",
            "proxy_set_header X-Forwarded-Proto $scheme;",
            "client_max_body_size 25m;",
            "location /uploads/ {",
            "return 404;",
        ),
        "Nginx staging config terminates HTTPS and proxies safely",
    )


def test_entrypoint_and_runner() -> None:
    entrypoint = read("deploy/docker-entrypoint.sh")
    contains_all(
        entrypoint,
        (
            "migrate)",
            "serve)",
            "--workers",
            "--proxy-headers",
            "--forwarded-allow-ips",
        ),
        "entrypoint separates migration and serve commands",
    )
    runner = read("backend/tests/run_checks.sh")
    check(
        "static runner includes staging configuration checks",
        "test_staging_configuration.py" in runner,
    )
    docs = read("docs/STAGING_DEPLOYMENT.md")
    contains_all(
        docs,
        (
            "docker-entrypoint.sh migrate",
            "docker-entrypoint.sh serve",
            "/api/health/ready",
            "RUN_DB_MIGRATIONS_ON_STARTUP=false",
        ),
        "staging documentation covers migration-first deployment",
    )


def main() -> int:
    test_python_syntax()
    test_production_configuration_guards()
    test_redis_readiness()
    test_upload_fallback_policy()
    test_migration_separation()
    test_docker_artifacts()
    test_staging_env_example()
    test_nginx_configuration()
    test_entrypoint_and_runner()
    passed = sum(checks)
    print("{}/{} staging configuration checks passed".format(passed, len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
