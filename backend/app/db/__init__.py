"""Database package: SQL models and the active complaint repository."""

from app.db.migrations import run_migrations
from app.db.repository import (
    MongoComplaintRepository,
    SQLComplaintRepository,
    close_repository,
    complaint_repo,
    complaint_store_name,
    init_complaint_repository,
    is_mongo_connected,
)
from app.db.sql_models import (
    AsyncSessionLocal,
    AuditLog,
    Base,
    Complaint,
    StatusEvent,
    User,
    engine,
    get_session,
    init_db,
    prune_expired_revocations,
)

__all__ = [
    "AsyncSessionLocal",
    "AuditLog",
    "Base",
    "Complaint",
    "MongoComplaintRepository",
    "SQLComplaintRepository",
    "StatusEvent",
    "User",
    "close_repository",
    "complaint_repo",
    "complaint_store_name",
    "engine",
    "get_session",
    "init_complaint_repository",
    "init_db",
    "is_mongo_connected",
    "prune_expired_revocations",
    "run_migrations",
]
