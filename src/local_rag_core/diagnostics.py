import os
import sqlite3
from pathlib import Path

from local_rag_core.config import (
    DB_PATH,
    LOCAL_RAG_ALLOW_FALLBACK,
)
from local_rag_core.models.resolver import (
    is_modelscope_available,
    resolve_model_source,
)


def _check_embedding_backend():
    """Return detailed embedding backend diagnostic fields."""
    from local_rag_core.config import LOCAL_RAG_EMBEDDING_BACKEND
    result = {
        "configured_backend": LOCAL_RAG_EMBEDDING_BACKEND,
        "dependency_available": False,
        "model_source": resolve_model_source().value,
        "model_cached": False,
        "model_loadable": False,
        "active_backend": "mock",
        "embedding_dimension": None,
        "fallback_active": True,
        "fallback_reason": "not_probed",
    }
    if LOCAL_RAG_EMBEDDING_BACKEND == "mock":
        result["active_backend"] = "mock"
        result["fallback_active"] = False
        result["fallback_reason"] = None
        return result
    try:
        import sentence_transformers  # noqa: F401
        result["dependency_available"] = True
    except ImportError:
        result["fallback_reason"] = "sentence_transformers_not_installed"
        return result
    if LOCAL_RAG_EMBEDDING_BACKEND in ("bge-m3", "auto"):
        result["active_backend"] = "bge-m3"
        result["fallback_active"] = False
        result["fallback_reason"] = None
        result["embedding_dimension"] = 1024
        cache_root = os.environ.get("LOCAL_RAG_MODEL_CACHE") or os.path.join(
            os.path.expanduser("~"), ".cache", "huggingface", "hub"
        )
        if os.path.isdir(os.path.join(cache_root, "models--BAAI--bge-m3")):
            result["model_cached"] = True
            result["model_loadable"] = True
        else:
            result["fallback_reason"] = "model_not_cached"
    return result


def _check_vector_backend():
    """Return detailed vector backend diagnostic fields."""
    result = {
        "configured_backend": "zvec",
        "dependency_available": False,
        "collection_openable": False,
        "active_backend": "simple_flat",
        "fallback_active": True,
        "fallback_reason": "not_probed",
    }
    try:
        import zvec  # noqa: F401
        result["dependency_available"] = True
    except ImportError:
        result["fallback_reason"] = "zvec_not_installed"
        return result
    result["active_backend"] = "zvec"
    result["fallback_active"] = False
    result["fallback_reason"] = None
    try:
        from local_rag_core.config import ZVEC_DIR
        result["collection_openable"] = ZVEC_DIR.exists()
    except Exception:
        result["collection_openable"] = False
        result["fallback_reason"] = "zvec_collection_error"
    return result


def _check_reranker_backend():
    """Return detailed reranker backend diagnostic fields."""
    result = {
        "configured_backend": "bge-reranker",
        "dependency_available": False,
        "model_cached": False,
        "model_loadable": False,
        "active_backend": "mock",
        "fallback_active": True,
        "fallback_reason": "not_probed",
    }
    try:
        from sentence_transformers import CrossEncoder  # noqa: F401
        result["dependency_available"] = True
    except ImportError:
        result["fallback_reason"] = "sentence_transformers_not_installed"
        return result
    result["active_backend"] = "bge-reranker"
    result["fallback_active"] = False
    result["fallback_reason"] = None
    cache_root = os.environ.get("LOCAL_RAG_MODEL_CACHE") or os.path.join(
        os.path.expanduser("~"), ".cache", "huggingface", "hub"
    )
    if os.path.isdir(os.path.join(cache_root, "models--BAAI--bge-reranker-large")):
        result["model_cached"] = True
        result["model_loadable"] = True
    return result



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
        # Per-backend detailed diagnostics
        "embedding_diag": {},
        "vector_diag": {},
        "reranker_diag": {},
        # Strict readiness
        "allow_fallback": LOCAL_RAG_ALLOW_FALLBACK,
        "strict_ready": False,
        "strict_failures": [],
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
        from mcp.server import Server  # noqa: F401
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

    # Populate per-backend diagnostics
    status["embedding_diag"] = _check_embedding_backend()
    status["vector_diag"] = _check_vector_backend()
    status["reranker_diag"] = _check_reranker_backend()

    # Sync legacy top-level fields from diag
    status["embedding_backend"] = status["embedding_diag"]["active_backend"]
    status["vector_backend"] = status["vector_diag"]["active_backend"]
    status["reranker_backend"] = status["reranker_diag"]["active_backend"]

    # Strict readiness: all backends must be non-fallback
    failures = []
    for name, diag in [
        ("embedding", status["embedding_diag"]),
        ("vector", status["vector_diag"]),
        ("reranker", status["reranker_diag"]),
    ]:
        if diag["fallback_active"]:
            failures.append(name + ":fallback_active(" + str(diag["fallback_reason"]) + ")")
    if status["mcp_dependency"] == "missing":
        failures.append("mcp:missing")
    if status["api_dependency"] == "missing":
        failures.append("api:missing")
    if status["database"] != "OK":
        failures.append("database:" + status["database"])
    status["strict_failures"] = failures
    status["strict_ready"] = len(failures) == 0

    return status
