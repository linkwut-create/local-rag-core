import importlib.util
import os
import sqlite3
from pathlib import Path

from local_rag_core.config import (
    DB_PATH,
    EMBEDDING_MODEL,
    LOCAL_RAG_ALLOW_FALLBACK,
    LOCAL_RAG_MODEL_CACHE,
    RERANK_MODEL,
)
from local_rag_core.models.resolver import (
    is_modelscope_available,
    resolve_model_source,
)


def _dependency_available(module_name: str) -> bool:
    """Return True when a dependency can be imported without importing it."""
    return importlib.util.find_spec(module_name) is not None


def _hf_model_cache_dir_name(model_name: str) -> str:
    """Return HuggingFace hub's directory name for a model id."""
    return "models--" + model_name.replace("/", "--")


def _candidate_hf_cache_roots() -> list[Path]:
    """Return possible HuggingFace hub roots used by the model resolver.

    ``resolver._effective_cache_dir("huggingface")`` passes
    LOCAL_RAG_MODEL_CACHE/huggingface to sentence-transformers. The underlying
    HF hub stores snapshots one level deeper, under ``hub``. Existing setups may
    also point LOCAL_RAG_MODEL_CACHE directly at either the HF home or hub.
    """
    roots: list[Path] = []

    def add(path: Path) -> None:
        resolved = path.expanduser()
        if resolved not in roots:
            roots.append(resolved)

    if LOCAL_RAG_MODEL_CACHE:
        base = Path(LOCAL_RAG_MODEL_CACHE)
        add(base)
        add(base / "hub")
        add(base / "huggingface")
        add(base / "huggingface" / "hub")

    hf_home = os.environ.get("HF_HOME")
    if hf_home:
        add(Path(hf_home))
        add(Path(hf_home) / "hub")

    st_home = os.environ.get("SENTENCE_TRANSFORMERS_HOME")
    if st_home:
        add(Path(st_home))
        add(Path(st_home) / "hub")

    add(Path.home() / ".cache" / "huggingface")
    add(Path.home() / ".cache" / "huggingface" / "hub")
    return roots


def _is_hf_model_cached(model_name: str) -> bool:
    cache_dir = _hf_model_cache_dir_name(model_name)
    return any((root / cache_dir).is_dir() for root in _candidate_hf_cache_roots())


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
        result["fallback_active"] = True
        result["fallback_reason"] = "mock_forced"
        result["embedding_dimension"] = 1024
        return result
    if _dependency_available("sentence_transformers"):
        result["dependency_available"] = True
    else:
        result["fallback_reason"] = "sentence_transformers_not_installed"
        return result
    if LOCAL_RAG_EMBEDDING_BACKEND in ("bge-m3", "auto"):
        result["active_backend"] = "bge-m3"
        result["fallback_active"] = False
        result["fallback_reason"] = None
        result["embedding_dimension"] = 1024
        result["model_cached"] = _is_hf_model_cached(EMBEDDING_MODEL)
        result["model_loadable"] = result["dependency_available"] and result["model_cached"]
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
    if _dependency_available("sentence_transformers"):
        result["dependency_available"] = True
    else:
        result["fallback_reason"] = "sentence_transformers_not_installed"
        return result
    result["active_backend"] = "bge-reranker"
    result["fallback_active"] = False
    result["fallback_reason"] = None
    result["model_cached"] = _is_hf_model_cached(RERANK_MODEL)
    result["model_loadable"] = result["dependency_available"] and result["model_cached"]
    return result




def check_integrity(db_path=DB_PATH, deep=False):
    """Run integrity checks on the knowledge base.

    Args:
        db_path: Path to the SQLite registry.
        deep: If True, also verify Zvec collections and chunk/vector consistency.

    Returns:
        dict with keys: ok (bool), checks (list of dicts), summary (str)
    """
    checks = []
    db_file = Path(db_path)

    # 1. SQLite PRAGMA integrity_check
    if db_file.exists():
        try:
            conn = sqlite3.connect(str(db_file))
            result = conn.execute("PRAGMA integrity_check").fetchone()[0]
            checks.append({
                "check": "sqlite_integrity",
                "ok": result == "ok",
                "detail": str(result),
            })
        except Exception as e:
            checks.append({
                "check": "sqlite_integrity",
                "ok": False,
                "detail": str(e),
            })
    else:
        checks.append({
            "check": "sqlite_integrity",
            "ok": False,
            "detail": f"Database file not found: {db_file}",
        })
        return {
            "ok": False,
            "checks": checks,
            "summary": "Database missing — cannot run integrity checks.",
        }

    # 2. Foreign key relationships
    try:
        conn.row_factory = sqlite3.Row
        orphan_chunks = conn.execute(
            "SELECT count(*) FROM chunks WHERE pack_id NOT IN (SELECT pack_id FROM packs)"
        ).fetchone()[0]
        checks.append({
            "check": "orphan_chunks",
            "ok": orphan_chunks == 0,
            "detail": f"{orphan_chunks} orphan chunks (no matching pack)",
        })

        orphan_fts = conn.execute(
            "SELECT count(*) FROM chunk_fts WHERE rowid NOT IN (SELECT rowid FROM chunks)"
        ).fetchone()[0]
        checks.append({
            "check": "orphan_fts_entries",
            "ok": orphan_fts == 0,
            "detail": f"{orphan_fts} orphan FTS entries",
        })

        # Duplicate chunk_ids
        dup_chunks = conn.execute(
            "SELECT count(*) FROM (SELECT chunk_id, count(*) as cnt FROM chunks GROUP BY chunk_id HAVING cnt > 1)"
        ).fetchone()[0]
        checks.append({
            "check": "duplicate_chunk_ids",
            "ok": dup_chunks == 0,
            "detail": f"{dup_chunks} duplicate chunk_ids",
        })
    except Exception as e:
        checks.append({
            "check": "foreign_key_check",
            "ok": False,
            "detail": str(e),
        })
    finally:
        conn.close()

    # 3. Pack path existence
    try:
        conn = sqlite3.connect(str(db_file))
        conn.row_factory = sqlite3.Row
        packs = conn.execute("SELECT pack_id, path FROM packs").fetchall()
        missing_paths = []
        for pack in packs:
            if pack["path"] and not Path(pack["path"]).exists():
                missing_paths.append(pack["pack_id"])
        checks.append({
            "check": "pack_paths_exist",
            "ok": len(missing_paths) == 0,
            "detail": f"Missing paths: {missing_paths}" if missing_paths else "All pack paths exist",
        })

        # Manifest parseable (check first pack)
        from local_rag_core.packs.manifest import load_manifest
        bad_manifests = []
        for pack in packs:
            manifest_path = Path(pack["path"]) / "manifest.json"
            if manifest_path.exists():
                try:
                    load_manifest(manifest_path)
                except Exception as e:
                    bad_manifests.append(f"{pack['pack_id']}: {e}")
        checks.append({
            "check": "manifests_parseable",
            "ok": len(bad_manifests) == 0,
            "detail": f"Bad manifests: {bad_manifests}" if bad_manifests else "All manifests parseable",
        })

        # Source type validity
        valid_types = {"private", "pack", "private_project", "source_code_index"}
        bad_types = conn.execute(
            "SELECT count(*) FROM packs WHERE source_type NOT IN "
            "('private', 'pack', 'private_project', 'source_code_index')"
        ).fetchone()[0]
        checks.append({
            "check": "valid_source_types",
            "ok": bad_types == 0,
            "detail": f"{bad_types} packs with invalid source_type",
        })
        conn.close()
    except Exception as e:
        checks.append({
            "check": "pack_path_check",
            "ok": False,
            "detail": str(e),
        })

    # 4. Deep: Zvec collections and chunk/vector consistency
    if deep:
        try:
            from local_rag_core.config import ZVEC_DIR
            from local_rag_core.vector.zvec_store import HAS_ZVEC
            
            if HAS_ZVEC and ZVEC_DIR.exists():
                import zvec
                zvec_packs = [d.name for d in ZVEC_DIR.iterdir() if d.is_dir()]
                bad_collections = []
                for pack_id in zvec_packs:
                    try:
                        col = zvec.open(path=str(ZVEC_DIR / pack_id))
                        # Just verify it opens
                        del col
                    except Exception as e:
                        bad_collections.append(f"{pack_id}: {e}")
                checks.append({
                    "check": "zvec_collections_openable",
                    "ok": len(bad_collections) == 0,
                    "detail": f"Bad collections: {bad_collections}" if bad_collections else f"{len(zvec_packs)} collections OK",
                })
            else:
                checks.append({
                    "check": "zvec_collections",
                    "ok": True,
                    "detail": "Zvec not available or no collections (skipped)",
                })
        except Exception as e:
            checks.append({
                "check": "zvec_deep_check",
                "ok": False,
                "detail": str(e),
            })

    all_ok = all(c["ok"] for c in checks)
    failed = [c["check"] for c in checks if not c["ok"]]
    summary = "All integrity checks passed." if all_ok else f"Failed: {failed}"

    return {
        "ok": all_ok,
        "checks": checks,
        "summary": summary,
    }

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
            if not _dependency_available("sentence_transformers"):
                raise ImportError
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
        if not _dependency_available("sentence_transformers"):
            raise ImportError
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
