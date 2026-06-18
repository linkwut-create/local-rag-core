import sqlite3
from pathlib import Path

from local_rag_core.config import DB_PATH
from local_rag_core.models.resolver import (
    is_modelscope_available,
    resolve_model_source,
)


def get_system_status(db_path: Path = DB_PATH) -> dict:
    """Detects and returns the diagnostic statuses of database, FTS5, and optional dependencies."""
    status = {
        "database": "ERROR",
        "fts5": "ERROR",
        "embedding_backend": "mock",
        "vector_backend": "simple_flat",
        "reranker_backend": "mock",
        "model_source": resolve_model_source().value,
        "modelscope_available": is_modelscope_available(),
        "mcp_dependency": "missing",
        "api_dependency": "missing",
        "registered_packs": 0,
        "indexed_chunks": 0,
        "disabled_packs": 0,
        "pack_status_counts": {},
        "pack_source_type_counts": {},
        "chunk_source_type_counts": {},
        "latest_pack_update": None,
        "latest_chunk_created": None,
        "latest_audit_action": None,
        "latest_audit_target": None,
        "latest_audit_at": None,
    }

    # 1. Database check
    db_file = Path(db_path)
    if db_file.exists():
        try:
            conn = sqlite3.connect(str(db_file))
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            status["database"] = "OK"
            
            # Count registered packs and indexed chunks
            # Verify tables exist first
            tables = [row[0] for row in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            if "packs" in tables:
                status["registered_packs"] = cursor.execute("SELECT count(*) FROM packs").fetchone()[0]
                status["disabled_packs"] = cursor.execute(
                    "SELECT count(*) FROM packs WHERE status = 'disabled'"
                ).fetchone()[0]
                status["pack_status_counts"] = {
                    row["status"]: row["count"]
                    for row in cursor.execute(
                        "SELECT status, count(*) AS count FROM packs GROUP BY status ORDER BY status"
                    ).fetchall()
                }
                status["pack_source_type_counts"] = {
                    row["source_type"]: row["count"]
                    for row in cursor.execute(
                        "SELECT source_type, count(*) AS count FROM packs GROUP BY source_type ORDER BY source_type"
                    ).fetchall()
                }
                latest_pack = cursor.execute(
                    "SELECT max(updated_at) AS latest FROM packs"
                ).fetchone()
                status["latest_pack_update"] = latest_pack["latest"] if latest_pack else None
            if "chunks" in tables:
                status["indexed_chunks"] = cursor.execute("SELECT count(*) FROM chunks").fetchone()[0]
                status["chunk_source_type_counts"] = {
                    row["source_type"]: row["count"]
                    for row in cursor.execute(
                        "SELECT source_type, count(*) AS count FROM chunks GROUP BY source_type ORDER BY source_type"
                    ).fetchall()
                }
                latest_chunk = cursor.execute(
                    "SELECT max(created_at) AS latest FROM chunks"
                ).fetchone()
                status["latest_chunk_created"] = latest_chunk["latest"] if latest_chunk else None
            if "audit_log" in tables:
                latest_audit = cursor.execute(
                    """
                    SELECT action, target, created_at
                    FROM audit_log
                    ORDER BY id DESC
                    LIMIT 1
                    """
                ).fetchone()
                if latest_audit:
                    status["latest_audit_action"] = latest_audit["action"]
                    status["latest_audit_target"] = latest_audit["target"]
                    status["latest_audit_at"] = latest_audit["created_at"]
                
            # 2. FTS5 check
            if "chunk_fts" in tables:
                status["fts5"] = "OK"
            conn.close()
        except Exception:
            status["database"] = "ERROR"
            status["fts5"] = "ERROR"
    else:
        status["database"] = "MISSING"
        status["fts5"] = "MISSING"

    # 3. Embedding Backend
    from local_rag_core.config import LOCAL_RAG_EMBEDDING_BACKEND
    if LOCAL_RAG_EMBEDDING_BACKEND == "mock":
        status["embedding_backend"] = "mock"
    elif LOCAL_RAG_EMBEDDING_BACKEND == "bge-m3":
        status["embedding_backend"] = "bge-m3"
    else:  # "auto"
        try:
            import sentence_transformers  # noqa: F401
            status["embedding_backend"] = "bge-m3"
        except ImportError:
            status["embedding_backend"] = "mock"

    # 4. Vector Backend
    try:
        import zvec  # noqa: F401
        status["vector_backend"] = "zvec"
    except ImportError:
        status["vector_backend"] = "simple_flat"

    # 5. Reranker Backend
    try:
        from sentence_transformers import CrossEncoder  # noqa: F401
        status["reranker_backend"] = "bge-reranker"
    except ImportError:
        status["reranker_backend"] = "mock"

    # 6. MCP Dependency
    try:
        import fastmcp  # noqa: F401
        status["mcp_dependency"] = "available"
    except ImportError:
        status["mcp_dependency"] = "missing"

    # 7. API Dependency
    try:
        import fastapi  # noqa: F401
        import uvicorn  # noqa: F401
        status["api_dependency"] = "available"
    except ImportError:
        status["api_dependency"] = "missing"

    return status
