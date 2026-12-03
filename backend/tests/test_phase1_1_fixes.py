"""Static and mocked Phase 1.1 hardening checks.

Run from the repository root: python3 backend/tests/test_phase1_1_fixes.py

This suite imports no application modules and never connects to PostgreSQL,
Redis, a database file, a server or a network port. It parses source with ``ast``
and executes selected functions against in-memory fakes. Shell behavior is
checked by running a temporary copy of the entrypoint with the real uvicorn
exec line replaced by ``printf``.
"""

import ast
import asyncio
import inspect
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from typing import Callable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]

checks: List[bool] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append(bool(condition))
    label = "[PASS] " if condition else "[FAIL] "
    print(label + name + ("" if condition else " — " + detail))


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def contains_all(text: str, needles, label: str) -> None:
    missing = [item for item in needles if item not in text]
    check(label, not missing, "missing: " + ", ".join(missing))


def load_functions(relative_path: str, names, extra=None):
    """Execute exact function definitions from a source file without importing it."""
    source = read(relative_path)
    tree = ast.parse(source, filename=relative_path)
    wanted = set(names)
    body = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in wanted
    ]
    found = {node.name for node in body}
    missing = sorted(wanted - found)
    if missing:
        check("load functions from " + relative_path, False, "missing: " + ", ".join(missing))
        return {}

    module = ast.Module(body=body, type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {
        "List": List,
        "Optional": Optional,
        "Tuple": Tuple,
        "Callable": Callable,
        "Connection": object,
        "AsyncEngine": object,
        "Settings": object,
    }
    namespace.update(extra or {})
    exec(compile(module, relative_path, "exec"), namespace)
    return namespace


class StubSettings:
    """Minimal settings object for validator behavior checks."""

    def __init__(self, **overrides) -> None:
        self.is_production = True
        self.sql_database_url = "postgresql+asyncpg://user:pass@db.internal:5432/appdb"
        self.run_migrations_on_startup = False
        self.jwt_secret_key = "a" * 48
        self.allowed_origins = ["https://staging.example.invalid"]
        self.debug = False
        self.access_token_expire_minutes = 1440
        self.allowed_hosts = ["staging.example.invalid"]
        self.seed_demo_data = False
        self.rate_limit_enabled = True
        self.rate_limit_backend = "redis"
        self.redis_url = "redis://cache.internal:6379/0"
        self.trust_proxy_headers = True
        self.storage_provider = "s3"
        self.cloud_storage_enabled = True
        self.supabase_storage_enabled = True
        self.supabase_url = "https://project-ref.supabase.co"
        self.supabase_service_role_key = "service-role-secret"
        self.supabase_storage_bucket = "complaint-images"
        self.municipal_integration_enabled = False
        self.__dict__.update(overrides)


class FakeConnection:
    def __init__(self, engine: "FakeEngine", label: int) -> None:
        self.engine = engine
        self.label = label
        self.dialect = SimpleNamespace(name=engine.dialect_name)
        self.holding_lock = False

    async def execute(self, statement, params=None):
        sql = str(statement)
        if "pg_advisory_xact_lock" in sql:
            if self.engine.lock is None:
                self.engine.lock = asyncio.Lock()
            await self.engine.lock.acquire()
            self.holding_lock = True
            self.engine.events.append(("lock_acquired", self.label))
            self.engine.events.append(("lock_params", dict(params or {})))
        else:
            self.engine.events.append(("sql", self.label, sql))
        return None

    async def run_sync(self, func, *args, **kwargs):
        result = func(self, *args, **kwargs)
        if inspect.isawaitable(result):
            result = await result
        return result


class FakeTransaction:
    def __init__(self, engine: "FakeEngine", label: int) -> None:
        self.engine = engine
        self.label = label
        self.connection = None

    async def __aenter__(self) -> FakeConnection:
        self.connection = FakeConnection(self.engine, self.label)
        return self.connection

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        if self.connection is not None and self.connection.holding_lock:
            self.engine.events.append(("lock_released", self.label))
            self.engine.lock.release()
        return False


class FakeEngine:
    def __init__(self, dialect_name: str = "postgresql") -> None:
        self.dialect_name = dialect_name
        self.lock = None
        self.events = []
        self.applied = set()
        self._labels = 0

    def begin(self) -> FakeTransaction:
        self._labels += 1
        return FakeTransaction(self, self._labels)


def test_python_syntax() -> None:
    for relative_path in (
        "backend/app/core/config.py",
        "backend/app/db/migrations.py",
        "backend/app/scripts/migrate_db.py",
        "backend/tests/test_phase1_1_fixes.py",
    ):
        try:
            ast.parse(read(relative_path), filename=relative_path)
            check("syntax OK: " + relative_path, True)
        except SyntaxError as exc:
            check("syntax OK: " + relative_path, False, str(exc))


def test_advisory_lock_static() -> None:
    migrations = read("backend/app/db/migrations.py")
    contains_all(
        migrations,
        (
            "_MIGRATION_ADVISORY_LOCK_KEY = 0x4149534D41525400",
            "async def _acquire_migration_lock(connection: Connection) -> bool:",
            'text("SELECT pg_advisory_xact_lock(:migration_lock_key)")',
            '{"migration_lock_key": _MIGRATION_ADVISORY_LOCK_KEY}',
            'if dialect_name != "postgresql":',
            "locked = await _acquire_migration_lock(connection)",
        ),
        "migrations use a transaction-scoped PostgreSQL advisory lock",
    )
    run_body = migrations[migrations.index("async def run_migrations") :]
    lock_pos = run_body.index("locked = await _acquire_migration_lock(connection)")
    ensure_pos = run_body.index("await connection.run_sync(_ensure_migrations_table)")
    check("advisory lock is acquired before version-table access", lock_pos < ensure_pos)


def test_advisory_lock_concurrency() -> None:
    source = read("backend/app/db/migrations.py")
    tree = ast.parse(source, filename="backend/app/db/migrations.py")
    lock_key = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "_MIGRATION_ADVISORY_LOCK_KEY"
            for target in node.targets
        ):
            lock_key = ast.literal_eval(node.value)
    check("advisory lock key is a stable signed 64-bit integer", isinstance(lock_key, int) and 0 < lock_key < 2**63)

    def fake_ensure(connection: FakeConnection) -> None:
        connection.engine.events.append(("ensure", connection.label))

    async def fake_applied(connection: FakeConnection) -> set:
        await asyncio.sleep(0)
        versions = set(connection.engine.applied)
        connection.engine.events.append(("read_versions", connection.label, tuple(sorted(versions))))
        return versions

    def fake_migration(version: int):
        async def migrate(connection: FakeConnection) -> None:
            connection.engine.events.append(("migration_start", connection.label, version))
            await asyncio.sleep(0.01)
            connection.engine.applied.add(version)
            connection.engine.events.append(("migration_end", connection.label, version))

        return migrate

    namespace = load_functions(
        "backend/app/db/migrations.py",
        {"_acquire_migration_lock", "run_migrations"},
        {
            "text": lambda statement: statement,
            "logger": SimpleNamespace(
                info=lambda *args, **kwargs: None,
                debug=lambda *args, **kwargs: None,
                warning=lambda *args, **kwargs: None,
                error=lambda *args, **kwargs: None,
            ),
            "_MIGRATION_ADVISORY_LOCK_KEY": lock_key,
            "_MIGRATIONS_TABLE": "schema_migrations",
            "_MIGRATIONS": ((1, "fake_1", fake_migration(1)), (2, "fake_2", fake_migration(2))),
            "_ensure_migrations_table": fake_ensure,
            "_applied_versions": fake_applied,
            "_quote": lambda identifier: '"' + identifier + '"',
            "_utc_now_iso": lambda: "2026-01-01T00:00:00Z",
        },
    )
    if not namespace:
        return

    async def run_two_jobs(engine: FakeEngine):
        await asyncio.gather(
            namespace["run_migrations"](engine),
            namespace["run_migrations"](engine),
        )
        return engine

    engine = asyncio.run(run_two_jobs(FakeEngine("postgresql")))
    events = engine.events
    starts = [event for event in events if event[0] == "migration_start"]
    ends = [event for event in events if event[0] == "migration_end"]
    acquires = [index for index, event in enumerate(events) if event[0] == "lock_acquired"]
    lock_params = [event[1] for event in events if event[0] == "lock_params"]

    def first_event_after_acquire(acquire_index: int) -> str:
        cursor = acquire_index + 1
        while cursor < len(events) and events[cursor][0] == "lock_params":
            cursor += 1
        return events[cursor][0] if cursor < len(events) else ""

    check(
        "concurrent jobs apply each migration version only once",
        sorted(event[2] for event in starts) == [1, 2]
        and len(starts) == len({event[2] for event in starts}),
        str(starts),
    )
    check(
        "second job waits until the first lock holder finishes",
        len(acquires) == 2 and acquires[1] > max(index for index, event in enumerate(events) if event[0] == "migration_end"),
        str(events),
    )
    check(
        "lock acquire precedes ensure/version reads in each job",
        len(acquires) == 2
        and all(first_event_after_acquire(index) == "ensure" for index in acquires),
        str(events[:6]),
    )
    check(
        "advisory lock uses the stable bind key",
        bool(lock_params) and all(params.get("migration_lock_key") == lock_key for params in lock_params),
        str(lock_params),
    )
    check("transaction-scoped lock is released after each job", sum(1 for event in events if event[0] == "lock_released") == 2)

    sqlite_engine = FakeEngine("sqlite")
    sqlite_applied = asyncio.run(namespace["run_migrations"](sqlite_engine))
    check(
        "SQLite development path does not request advisory locks",
        sqlite_applied == [1, 2] and not any("lock" in str(event[0]) for event in sqlite_engine.events),
    )


def test_validation_split() -> None:
    config = read("backend/app/core/config.py")
    contains_all(
        config,
        (
            "def validate_database_settings(runtime_settings: \"Settings\") -> List[str]:",
            "problems: List[str] = validate_database_settings(runtime_settings)",
            "Supabase Storage is required in production",
        ),
        "database-only and full production validators are separated",
    )
    contains_all(
        read("backend/app/scripts/migrate_db.py"),
        ("validate_database_settings(settings)", "await init_db()"),
        "migration CLI uses database-only validation",
    )
    main_source = read("backend/app/main.py")
    contains_all(
        main_source,
        ("validate_production_settings(settings)",),
        "application startup retains full production validation",
    )
    check(
        "application startup does not use database-only validation",
        "validate_database_settings(settings)" not in main_source,
    )

    placeholder_values = {"", "changeme", "replace-me", "your-gemini-api-key"}
    namespace = load_functions(
        "backend/app/core/config.py",
        {"_is_real", "_is_configured", "validate_database_settings", "validate_production_settings"},
        {"_PLACEHOLDER_VALUES": placeholder_values},
    )
    if not namespace:
        return
    database_validator = namespace["validate_database_settings"]
    full_validator = namespace["validate_production_settings"]

    check(
        "database validator ignores unrelated application settings",
        database_validator(StubSettings(jwt_secret_key="", redis_url="", storage_provider="local")) == [],
    )
    check(
        "database validator rejects SQLite in production",
        any("SQL_DATABASE_URL" in problem for problem in database_validator(StubSettings(sql_database_url="sqlite+aiosqlite:///./local_agent.db"))),
    )
    check(
        "database validator rejects startup migrations in production",
        any("RUN_DB_MIGRATIONS_ON_STARTUP" in problem for problem in database_validator(StubSettings(run_migrations_on_startup=True))),
    )
    check(
        "full validator includes database checks",
        any("SQL_DATABASE_URL" in problem for problem in full_validator(StubSettings(sql_database_url="sqlite+aiosqlite:///./local_agent.db"))),
    )
    check(
        "full validator requires Supabase Storage in production",
        any(
            "Supabase Storage is required" in problem
            for problem in full_validator(StubSettings(supabase_storage_enabled=False))
        ),
    )
    check(
        "full validator rejects a non-HTTPS Supabase URL",
        any(
            "SUPABASE_URL must be" in problem
            for problem in full_validator(
                StubSettings(supabase_url="http://project-ref.supabase.co")
            )
        ),
    )
    check(
        "full validator requires the service-role key, not just the anon key",
        any(
            "SUPABASE_SERVICE_ROLE_KEY" in problem
            for problem in full_validator(StubSettings(supabase_service_role_key=""))
        ),
    )
    check(
        "full validator accepts complete Supabase Storage settings",
        full_validator(StubSettings()) == [],
    )
    check(
        "development settings keep local storage and startup migrations",
        database_validator(StubSettings(is_production=False, sql_database_url="sqlite+aiosqlite:///./local_agent.db", run_migrations_on_startup=True)) == []
        and full_validator(StubSettings(is_production=False, storage_provider="local", run_migrations_on_startup=True)) == [],
    )


def run_entrypoint(env_overrides, args=("serve",)):
    """Run a mocked copy of the entrypoint without touching /app or uvicorn."""
    script = read("deploy/docker-entrypoint.sh")
    script = script.replace("cd /app/backend", 'cd "$PHASE11_TEST_ROOT"')
    script = script.replace(
        'exec "$PY" "${UVICORN_ARGS[@]}" "$@"',
        'printf "%s\\n" "${UVICORN_ARGS[@]}" "$@"',
    )
    with tempfile.TemporaryDirectory() as temp_dir:
        script_path = Path(temp_dir) / "entrypoint.sh"
        script_path.write_text(script, encoding="utf-8")
        environment = dict(os.environ)
        environment.update(
            {
                "PHASE11_TEST_ROOT": temp_dir,
                "PYTHON_BIN": "fake-python",
                "TRUST_PROXY_HEADERS": "false",
                "FORWARDED_ALLOW_IPS": "",
                "WEB_CONCURRENCY": "2",
                "PORT": "8000",
            }
        )
        environment.update(env_overrides)
        return subprocess.run(
            ["bash", str(script_path), *args],
            cwd=temp_dir,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )


def test_entrypoint_fail_closed() -> None:
    entrypoint = read("deploy/docker-entrypoint.sh")
    contains_all(
        entrypoint,
        (
            'FORWARDED_IPS="${FORWARDED_ALLOW_IPS:-}"',
            "FORWARDED_ALLOW_IPS must be set when TRUST_PROXY_HEADERS=true",
            "FORWARDED_ALLOW_IPS must be replaced with a real proxy CIDR",
            "FORWARDED_ALLOW_IPS must not be loopback-only when TRUST_PROXY_HEADERS=true",
            "--proxy-headers",
            "--forwarded-allow-ips",
        ),
        "entrypoint contains explicit fail-closed proxy checks",
    )

    missing = run_entrypoint({"TRUST_PROXY_HEADERS": "true"})
    check("missing FORWARDED_ALLOW_IPS fails closed", missing.returncode == 2 and "must be set" in missing.stderr, missing.stderr)

    loopback = run_entrypoint({"TRUST_PROXY_HEADERS": "true", "FORWARDED_ALLOW_IPS": "127.0.0.1"})
    check("loopback-only FORWARDED_ALLOW_IPS fails closed", loopback.returncode == 2 and "loopback-only" in loopback.stderr, loopback.stderr)

    placeholder = run_entrypoint({"TRUST_PROXY_HEADERS": "true", "FORWARDED_ALLOW_IPS": "REPLACE_WITH_PROXY_CIDR"})
    check("placeholder FORWARDED_ALLOW_IPS fails closed", placeholder.returncode == 2 and "replaced" in placeholder.stderr, placeholder.stderr)

    valid = run_entrypoint({"TRUST_PROXY_HEADERS": "true", "FORWARDED_ALLOW_IPS": "10.0.0.0/8"})
    check(
        "real proxy CIDR enables forwarded headers",
        valid.returncode == 0
        and "--proxy-headers" in valid.stdout
        and "10.0.0.0/8" in valid.stdout,
        valid.stdout + valid.stderr,
    )

    mixed = run_entrypoint({"TRUST_PROXY_HEADERS": "true", "FORWARDED_ALLOW_IPS": "127.0.0.1,10.0.0.0/8"})
    check("mixed loopback plus real proxy CIDR is accepted", mixed.returncode == 0, mixed.stdout + mixed.stderr)

    untrusted = run_entrypoint({"TRUST_PROXY_HEADERS": "false"})
    check(
        "proxy headers are not enabled when header trust is off",
        untrusted.returncode == 0 and "--proxy-headers" not in untrusted.stdout,
        untrusted.stdout + untrusted.stderr,
    )


def test_documentation_and_network() -> None:
    contains_all(
        read("Dockerfile"),
        ("FROM python:3.11.18-slim", "-c constraints-python3.11.txt"),
        "Docker image pins verified Python 3.11.18",
    )
    contains_all(
        read("README.md"),
        ("Supabase Storage", "local upload fallback is development-only"),
        "README documents development-only local upload fallback",
    )
    contains_all(
        read(".env.example"),
        ("development only", "SUPABASE_SERVICE_ROLE_KEY"),
        "env example documents development-only local upload fallback",
    )
    contains_all(
        read("deploy/nginx/staging.conf"),
        ('Docker DNS/network alias "backend"', "docs/STAGING_DEPLOYMENT.md", "server backend:8000;"),
        "Nginx config documents the required backend alias",
    )
    contains_all(
        read("docs/STAGING_DEPLOYMENT.md"),
        (
            "docker network create smartagent-staging",
            "--network smartagent-staging",
            "--network-alias backend",
            "database settings only",
            "full production validation",
            "fails closed",
        ),
        "staging docs define the shared network and backend alias",
    )
    contains_all(
        read("deploy/staging.env.example"),
        ("non-loopback and not a placeholder", "fails closed"),
        "staging example documents proxy fail-closed requirements",
    )
    contains_all(
        read("backend/tests/run_checks.sh"),
        ("test_staging_configuration.py", "test_phase1_1_fixes.py"),
        "static runner includes Phase 1.1 checks",
    )


def main() -> int:
    test_python_syntax()
    test_advisory_lock_static()
    test_advisory_lock_concurrency()
    test_validation_split()
    test_entrypoint_fail_closed()
    test_documentation_and_network()
    passed = sum(checks)
    print("{}/{} Phase 1.1 checks passed".format(passed, len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
