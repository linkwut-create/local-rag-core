from datetime import UTC, datetime
from pathlib import Path

from local_rag_core.config import DB_PATH
from local_rag_core.db.sqlite import db_session, log_audit
from local_rag_core.packs.manifest import load_manifest
from local_rag_core.schemas import Pack


class PackRegistry:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path

    def register_pack(self, manifest_path: Path) -> Pack:
        """Registers a pack from its manifest file path and updates the SQLite database."""
        manifest_path = Path(manifest_path).resolve()
        manifest = load_manifest(manifest_path)
        pack_dir = manifest_path.parent
        
        now = datetime.now(UTC).isoformat()
        
        with db_session(self.db_path) as conn:
            # Check if pack already exists
            cursor = conn.execute("SELECT created_at FROM packs WHERE pack_id = ?", (manifest.pack_id,))
            row = cursor.fetchone()
            created_at = row["created_at"] if row else now
            
            # Upsert into packs table
            conn.execute(
                """
                INSERT INTO packs (
                    pack_id, name, source_type, domain, description, version,
                    status, path, manifest_path, embedding_model, chunker_version,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(pack_id) DO UPDATE SET
                    name=excluded.name,
                    source_type=excluded.source_type,
                    domain=excluded.domain,
                    description=excluded.description,
                    version=excluded.version,
                    status=excluded.status,
                    path=excluded.path,
                    manifest_path=excluded.manifest_path,
                    embedding_model=excluded.embedding_model,
                    chunker_version=excluded.chunker_version,
                    updated_at=excluded.updated_at
                """,
                (
                    manifest.pack_id,
                    manifest.name,
                    manifest.source_type,
                    manifest.domain,
                    manifest.description,
                    manifest.version,
                    manifest.status,
                    str(pack_dir),
                    str(manifest_path),
                    manifest.embedding_model,
                    manifest.chunker_version,
                    created_at,
                    now
                )
            )
            
            # Audit log
            log_audit(
                conn=conn,
                action="register_pack",
                target=manifest.pack_id,
                payload={
                    "name": manifest.name,
                    "source_type": manifest.source_type,
                    "version": manifest.version,
                    "status": manifest.status
                }
            )
            
            # Fetch and return the registered Pack object
            cursor = conn.execute("SELECT * FROM packs WHERE pack_id = ?", (manifest.pack_id,))
            row = cursor.fetchone()
            return Pack(**dict(row))

    def list_packs(self, source_type: str | None = None) -> list[Pack]:
        """Lists all registered packs from the database, optionally filtering by source_type."""
        query = "SELECT * FROM packs"
        params = []
        if source_type:
            query += " WHERE source_type = ?"
            params.append(source_type)
            
        with db_session(self.db_path) as conn:
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            return [Pack(**dict(row)) for row in rows]

    def get_pack(self, pack_id: str) -> Pack | None:
        """Gets a pack by its pack_id."""
        with db_session(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM packs WHERE pack_id = ?", (pack_id,))
            row = cursor.fetchone()
            if row:
                return Pack(**dict(row))
            return None

    def enable_pack(self, pack_id: str) -> Pack:
        """Enables a registered pack, setting status to 'enabled'."""
        now = datetime.now(UTC).isoformat()
        with db_session(self.db_path) as conn:
            # Verify exists
            cursor = conn.execute("SELECT status FROM packs WHERE pack_id = ?", (pack_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Pack with ID '{pack_id}' is not registered.")
                
            conn.execute(
                "UPDATE packs SET status = 'enabled', updated_at = ? WHERE pack_id = ?",
                (now, pack_id)
            )
            
            log_audit(conn=conn, action="enable_pack", target=pack_id)
            
            cursor = conn.execute("SELECT * FROM packs WHERE pack_id = ?", (pack_id,))
            return Pack(**dict(cursor.fetchone()))

    def disable_pack(self, pack_id: str) -> Pack:
        """Disables a registered pack, setting status to 'disabled'."""
        now = datetime.now(UTC).isoformat()
        with db_session(self.db_path) as conn:
            # Verify exists
            cursor = conn.execute("SELECT status FROM packs WHERE pack_id = ?", (pack_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Pack with ID '{pack_id}' is not registered.")
                
            conn.execute(
                "UPDATE packs SET status = 'disabled', updated_at = ? WHERE pack_id = ?",
                (now, pack_id)
            )
            
            log_audit(conn=conn, action="disable_pack", target=pack_id)
            
            cursor = conn.execute("SELECT * FROM packs WHERE pack_id = ?", (pack_id,))
            return Pack(**dict(cursor.fetchone()))
