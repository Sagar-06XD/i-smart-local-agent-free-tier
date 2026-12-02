"""
Versioned, dependency-free async schema migrations for the SQL store.

The runner is deliberately small: applied versions are recorded in
``schema_migrations`` and each pending version runs at most once. It never
drops tables, deletes rows or rewrites existing data, and the same code works
on SQLite (development) and PostgreSQL (production) via SQLAlchemy inspection.
On PostgreSQL a transaction-scoped advisory lock serializes concurrent migration
jobs before they inspect or modify the version table.

Complaint ``status`` stays a plain ``VARCHAR`` column: the additional workflow
states (``under_review`` and ``rejected``) need no enum or type change. This
module only guarantees the columns that the status workflow relies on and
creates the indexes used by list, GIS and admin queries.
"""

import logging
from datetime import datetime, timezone
from typing import Callable, List, Optional, Set, Tuple

from sqlalchemy import Connection, inspect, text
from sqlalchemy.ext.asyncio import AsyncEngine

logger = logging.getLogger(__name__)

_MIGRATIONS_TABLE = "schema_migrations"
_COMPLAINTS_TABLE = "complaints"
# Positive signed 64-bit key derived from "AISMART\0"; stable across deploys.
_MIGRATION_ADVISORY_LOCK_KEY = 0x4149534D41525400

# (column, DDL type/constraints); applied only when the column is absent.
_STATUS_COLUMNS: Tuple[Tuple[str, str], ...] = (
    ("status", "VARCHAR(40) NOT NULL DEFAULT 'submitted'"),
    ("updated_at", "VARCHAR(32)"),
)

# (index name, columns); created only when the index is absent.
_COMPLAINT_INDEXES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("ix_complaints_status", ("status",)),
    ("ix_complaints_category", ("category",)),
    ("ix_complaints_city", ("city",)),
    ("ix_complaints_created_at", ("created_at",)),
    ("ix_complaints_owner_id", ("owner_id",)),
    ("ix_complaints_is_demo", ("is_demo",)),
    ("ix_complaints_city_status", ("city", "status")),
    ("ix_complaints_category_city", ("category", "city")),
    ("ix_complaints_updated_at", ("updated_at",)),
)


def _utc_now_iso() -> str:
    """UTC timestamp in the same ISO-8601 format used by the ORM models."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _quote(identifier: str) -> str:
    """Quote an internal identifier for both SQLite and PostgreSQL."""
    return '"' + identifier.replace('"', '""') + '"'


def _table_names(connection: Connection) -> Set[str]:
    return set(inspect(connection).get_table_names())


def _column_names(connection: Connection, table: str) -> Set[str]:
    return {str(column["name"]) for column in inspect(connection).get_columns(table)}


def _index_names(connection: Connection, table: str) -> Set[str]:
    return {str(index["name"]) for index in inspect(connection).get_indexes(table) if index.get("name")}


def _add_column_if_missing(connection: Connection, table: str, column: str, ddl_type: str) -> bool:
    """Add one column only when inspection says it is absent; never alter rows."""
    if column in _column_names(connection, table):
        return False
    statement = "ALTER TABLE {} ADD COLUMN {} {}".format(
        _quote(table), _quote(column), ddl_type
    )
    connection.execute(text(statement))
    logger.info("Added missing column %s.%s", table, column)
    return True


def _create_index_if_missing(
    connection: Connection, name: str, table: str, columns: Tuple[str, ...]
) -> bool:
    """Create a non-unique index only when inspection says it is absent."""
    if name in _index_names(connection, table):
        return False
    # Inspection is the portable guard; IF NOT EXISTS additionally protects
    # SQLite and PostgreSQL from a concurrent startup creating the same index.
    guarded = "IF NOT EXISTS " if connection.dialect.name in ("sqlite", "postgresql") else ""
    statement = "CREATE INDEX {}{} ON {} ({})".format(
        guarded,
        _quote(name),
        _quote(table),
        ", ".join(_quote(column) for column in columns),
    )
    connection.execute(text(statement))
    logger.info("Created index %s", name)
    return True


def _ensure_migrations_table(connection: Connection) -> None:
    connection.execute(
        text(
            "CREATE TABLE IF NOT EXISTS {} ("
            '"version" INTEGER NOT NULL PRIMARY KEY, '
            '"applied_at" VARCHAR(32) NOT NULL)'.format(_quote(_MIGRATIONS_TABLE))
        )
    )


def _applied_versions(connection: Connection) -> Set[int]:
    rows = connection.execute(text('SELECT "version" FROM {}'.format(_quote(_MIGRATIONS_TABLE))))
    return {int(row[0]) for row in rows}


def _migration_001_status_columns(connection: Connection) -> None:
    """Guarantee the string status column and the last-update timestamp."""
    if _COMPLAINTS_TABLE not in _table_names(connection):
        return  # create_all() provides the table on a brand-new database.
    for column, ddl_type in _STATUS_COLUMNS:
        _add_column_if_missing(connection, _COMPLAINTS_TABLE, column, ddl_type)


def _migration_002_complaint_indexes(connection: Connection) -> None:
    """Create the indexes used by complaint listing, GIS and admin queries."""
    if _COMPLAINTS_TABLE not in _table_names(connection):
        return
    for name, columns in _COMPLAINT_INDEXES:
        _create_index_if_missing(connection, name, _COMPLAINTS_TABLE, columns)


_REVOKED_TABLE = "revoked_tokens"


def _migration_003_revoked_tokens(connection: Connection) -> None:
    """Create the logout revocation list when it is missing (never drops rows)."""
    if _REVOKED_TABLE in _table_names(connection):
        return
    connection.execute(
        text(
            "CREATE TABLE IF NOT EXISTS {} ("
            '"jti" VARCHAR(64) NOT NULL PRIMARY KEY, '
            '"user_id" VARCHAR(36), '
            '"expires_at" VARCHAR(32) NOT NULL, '
            '"revoked_at" VARCHAR(32) NOT NULL)'.format(_quote(_REVOKED_TABLE))
        )
    )
    connection.execute(
        text(
            "CREATE INDEX IF NOT EXISTS {} ON {} ({})".format(
                _quote("ix_revoked_tokens_user_id"), _quote(_REVOKED_TABLE), _quote("user_id")
            )
        )
    )
    connection.execute(
        text(
            "CREATE INDEX IF NOT EXISTS {} ON {} ({})".format(
                _quote("ix_revoked_tokens_expires_at"),
                _quote(_REVOKED_TABLE),
                _quote("expires_at"),
            )
        )
    )
    logger.info("Created table %s", _REVOKED_TABLE)


_MUNICIPAL_COMPLAINT_COLUMNS: Tuple[Tuple[str, str], ...] = (
    ("municipal_reference_id", "VARCHAR(100)"),
    ("municipal_status", "VARCHAR(60)"),
    ("municipal_department", "VARCHAR(120)"),
    ("municipal_category", "VARCHAR(80)"),
    ("municipal_last_synced_at", "VARCHAR(32)"),
    ("municipal_last_error", "VARCHAR(255)"),
)


def _migration_004_municipal_integration(connection: Connection) -> None:
    """Add optional municipal linkage fields; existing complaint rows are untouched."""
    if _COMPLAINTS_TABLE not in _table_names(connection):
        return
    for column, ddl_type in _MUNICIPAL_COMPLAINT_COLUMNS:
        _add_column_if_missing(connection, _COMPLAINTS_TABLE, column, ddl_type)
    _create_index_if_missing(
        connection,
        "ix_complaints_municipal_reference_id",
        _COMPLAINTS_TABLE,
        ("municipal_reference_id",),
    )


_MIGRATIONS: Tuple[Tuple[int, str, Callable[[Connection], None]], ...] = (
    (1, "status_workflow_columns", _migration_001_status_columns),
    (2, "complaint_query_indexes", _migration_002_complaint_indexes),
    (3, "logout_revocation_list", _migration_003_revoked_tokens),
    (4, "municipal_integration_fields", _migration_004_municipal_integration),
)


async def _acquire_migration_lock(connection: Connection) -> bool:
    """Serialize PostgreSQL migration jobs; no-op for other dialects.

    ``pg_advisory_xact_lock`` is held by the surrounding ``engine.begin()``
    transaction and is released automatically on commit or rollback.
    """
    dialect_name = str(getattr(getattr(connection, "dialect", None), "name", "") or "")
    if dialect_name != "postgresql":
        return False
    await connection.execute(
        text("SELECT pg_advisory_xact_lock(:migration_lock_key)"),
        {"migration_lock_key": _MIGRATION_ADVISORY_LOCK_KEY},
    )
    return True


async def run_migrations(engine: Optional[AsyncEngine] = None) -> List[int]:
    """
    Apply all pending migrations once, in version order.

    ``engine`` defaults to the configured async engine, imported lazily so
    ``sql_models`` can call this helper without a circular import. Returns the
    versions applied by this call; an empty list means the schema was current.
    Connection URLs and secrets are never logged.
    """
    if engine is None:
        from app.db.sql_models import engine as configured_engine

        engine = configured_engine

    applied: List[int] = []
    async with engine.begin() as connection:
        locked = await _acquire_migration_lock(connection)
        await connection.run_sync(_ensure_migrations_table)
        existing = await connection.run_sync(_applied_versions)
        for version, name, migration in _MIGRATIONS:
            if version in existing:
                continue
            await connection.run_sync(migration)
            await connection.execute(
                text(
                    'INSERT INTO {} ("version", "applied_at") '
                    "VALUES (:version, :applied_at)".format(_quote(_MIGRATIONS_TABLE))
                ),
                {"version": version, "applied_at": _utc_now_iso()},
            )
            applied.append(version)
            logger.info("Applied schema migration %s (%s)", version, name)
    if locked:
        logger.debug("PostgreSQL migration advisory lock released at commit.")
    if not applied:
        logger.debug("Schema migrations already up to date.")
    return applied
