import json
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime

from local_rag_core.config import DB_PATH
from local_rag_core.db.migrations import get_connection, run_migrations


@contextmanager
def db_session(db_path = DB_PATH) -> Generator[sqlite3.Connection, None, None]:
    """Provide a transactional database connection session."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db(db_path = DB_PATH) -> None:
    """Initialize the database schema by running migrations."""
    with db_session(db_path) as conn:
        run_migrations(conn)

def log_audit(
    conn: sqlite3.Connection,
    action: str,
    target: str,
    actor: str | None = "system",
    payload: dict | None = None
) -> None:
    """Inserts a record into the audit_log table."""
    payload_json = json.dumps(payload) if payload else None
    created_at = datetime.now(UTC).isoformat()
    conn.execute(
        "INSERT INTO audit_log (action, actor, target, payload_json, created_at) VALUES (?, ?, ?, ?, ?)",
        (action, actor, target, payload_json, created_at)
    )
