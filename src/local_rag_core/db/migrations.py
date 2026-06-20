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



SOURCE_TYPES = ('private', 'pack', 'private_project', 'source_code_index')


def migrate_source_type_constraint(conn: sqlite3.Connection) -> None:
    """Recreate packs/chunks tables if their source_type CHECK is outdated.

    SQLite cannot drop constraints, so we copy data into new tables.
    """
    allowed = ", ".join(repr(t) for t in SOURCE_TYPES)
    # Check current constraint on chunks
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='chunks'").fetchone()
    current_sql = row["sql"] if row else ""
    if allowed in current_sql:
        return

    conn.execute("PRAGMA foreign_keys = OFF;")
    # packs
    conn.execute("ALTER TABLE packs RENAME TO packs_old;")
    conn.execute(f"""
    CREATE TABLE packs (
        pack_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        source_type TEXT NOT NULL CHECK(source_type IN ({allowed})),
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
    conn.execute(f"""
    INSERT INTO packs SELECT * FROM packs_old WHERE source_type IN ({allowed});
    """)
    conn.execute("DROP TABLE packs_old;")

    # chunks
    conn.execute("ALTER TABLE chunks RENAME TO chunks_old;")
    conn.execute(f"""
    CREATE TABLE chunks (
        chunk_id TEXT PRIMARY KEY,
        pack_id TEXT NOT NULL,
        source_type TEXT NOT NULL CHECK(source_type IN ({allowed})),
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
    conn.execute(f"""
    INSERT INTO chunks SELECT * FROM chunks_old WHERE source_type IN ({allowed});
    """)
    conn.execute("DROP TABLE chunks_old;")
    conn.execute("PRAGMA foreign_keys = ON;")
    migrate_source_type_constraint(conn)
    conn.commit()

def run_migrations(conn: sqlite3.Connection) -> None:
    """Runs database migrations to create the required tables."""
    # packs table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS packs (
        pack_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        source_type TEXT NOT NULL CHECK(source_type IN ('private', 'pack', 'private_project', 'source_code_index')),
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
        source_type TEXT NOT NULL CHECK(source_type IN ('private', 'pack', 'private_project', 'source_code_index')),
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

    # schema_version metadata table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS schema_version (
        id INTEGER PRIMARY KEY CHECK(id = 1),
        version INTEGER NOT NULL,
        upgraded_at TEXT NOT NULL,
        description TEXT
    );
    """)

    # Insert initial version if not present
    existing = conn.execute(
        "SELECT version FROM schema_version WHERE id = 1"
    ).fetchone()
    if not existing:
        from datetime import UTC, datetime
        conn.execute(
            "INSERT INTO schema_version (id, version, upgraded_at, description) VALUES (?, ?, ?, ?)",
            (1, 1, datetime.now(UTC).isoformat(), "Initial schema"),
        )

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

    migrate_source_type_constraint(conn)
    conn.commit()
