import sqlite3
from pathlib import Path

from local_rag_core.config import DB_PATH


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Gets a connection to the SQLite database with row factory enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    # Enable foreign keys and WAL mode for high concurrency
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn

def run_migrations(conn: sqlite3.Connection) -> None:
    """Runs database migrations to create the required tables."""
    # packs table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS packs (
        pack_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        source_type TEXT NOT NULL CHECK(source_type IN ('private', 'pack', 'private_project')),
        domain TEXT,
        description TEXT,
        version TEXT,
        status TEXT NOT NULL CHECK(status IN ('installed', 'indexed', 'enabled', 'disabled', 'broken')),
        path TEXT NOT NULL,
        manifest_path TEXT,
        embedding_model TEXT,
        chunker_version TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """)

    # chunks table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS chunks (
        chunk_id TEXT PRIMARY KEY,
        pack_id TEXT NOT NULL,
        source_type TEXT NOT NULL CHECK(source_type IN ('private', 'pack', 'private_project')),
        title TEXT,
        text TEXT NOT NULL,
        source_path TEXT,
        url TEXT,
        page INTEGER,
        section TEXT,
        language TEXT,
        token_count INTEGER,
        checksum TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY(pack_id) REFERENCES packs(pack_id)
    );
    """)

    # chunk_fts FTS5 table
    conn.execute("""
    CREATE VIRTUAL TABLE IF NOT EXISTS chunk_fts USING fts5(
        chunk_id UNINDEXED,
        title,
        text,
        section,
        pack_id UNINDEXED,
        source_type UNINDEXED
    );
    """)

    # audit_log table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        action TEXT NOT NULL,
        actor TEXT,
        target TEXT,
        payload_json TEXT,
        created_at TEXT NOT NULL
    );
    """)

    conn.commit()
