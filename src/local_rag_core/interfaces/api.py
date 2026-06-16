import hmac
import os
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel

from local_rag_core.config import DB_PATH
from local_rag_core.db.sqlite import db_session, init_db
from local_rag_core.packs.manager import PackManager
from local_rag_core.retrieve.hybrid import RetrieverService
from local_rag_core.schemas import Pack, SearchQuery, SearchResult

API_TOKEN = os.getenv("LOCAL_RAG_API_TOKEN")
API_ALLOWED_ROOTS = tuple(
    Path(value).resolve()
    for value in os.getenv("LOCAL_RAG_ALLOWED_ROOTS", "").split(os.pathsep)
    if value.strip()
)


def require_write_access(
    token: Annotated[str | None, Header(alias="X-Local-RAG-Token")] = None,
) -> None:
    """Require an explicitly configured token for every mutating endpoint."""
    if not API_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Write API is disabled until LOCAL_RAG_API_TOKEN is configured.",
        )
    if token is None or not hmac.compare_digest(token, API_TOKEN):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid local RAG API token.",
        )


def require_allowed_path(raw_path: str) -> Path:
    """Resolve a user path and ensure it remains under an allowed root."""
    if not API_ALLOWED_ROOTS:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Path-based API writes are disabled until "
                "LOCAL_RAG_ALLOWED_ROOTS is configured."
            ),
        )
    resolved = Path(raw_path).resolve()
    if not any(
        resolved == root or root in resolved.parents
        for root in API_ALLOWED_ROOTS
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Path is outside configured allowed roots: {raw_path}",
        )
    return resolved


class ProjectIngestRequest(BaseModel):
    path: str
    project: str

class ProjectIngestResponse(BaseModel):
    status: str
    path: str
    project: str
    chunks_inserted: int

class PackBuildRequest(BaseModel):
    pack_id: str
    source_dir: str
    name: str
    domain: str | None = None
    description: str | None = None

class PackExportRequest(BaseModel):
    pack_id: str
    output_path: str | None = None

class PackImportRequest(BaseModel):
    archive_path: str

app = FastAPI(
    title="local-rag-core API",
    description="Headless local knowledge library HTTP API layer",
    version="0.3.3"
)

@app.get("/health", status_code=status.HTTP_200_OK)
def health():
    """Checks the health of the database and indexing systems."""
    try:
        init_db(DB_PATH)
        with db_session(DB_PATH) as conn:
            pack_count = conn.execute("SELECT count(*) as count FROM packs").fetchone()["count"]
            chunk_count = conn.execute("SELECT count(*) as count FROM chunks").fetchone()["count"]
            audit_count = conn.execute("SELECT count(*) as count FROM audit_log").fetchone()["count"]
            
        from local_rag_core.diagnostics import get_system_status
        diagnostics = get_system_status(DB_PATH)
            
        return {
            "status": "OK",
            "db_path": str(DB_PATH),
            "registered_packs": pack_count,
            "indexed_chunks": chunk_count,
            "audit_log_records": audit_count,
            "diagnostics": diagnostics
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"System Health Error: {e}"
        )

@app.get("/packs", response_model=list[Pack])
def list_packs():
    """Lists all registered packs and private knowledge bases."""
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        return manager.registry.list_packs()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list packs: {e}"
        )

@app.post("/search", response_model=list[SearchResult])
def search(body: SearchQuery):
    """Performs a search (hybrid, semantic, or keyword) across the database."""
    try:
        init_db(DB_PATH)
        retriever = RetrieverService(db_path=DB_PATH)
        results = retriever.search(
            query=body.query,
            limit=body.limit,
            mode=body.mode,
            scope_private=body.scope_private,
            scope_packs=body.scope_packs,
            rerank=body.rerank
        )
        return results
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Search failed: {e}"
        )

@app.get("/chunks/{chunk_id}")
def get_chunk(chunk_id: str):
    """Gets the details and full content of a single chunk."""
    try:
        init_db(DB_PATH)
        with db_session(DB_PATH) as conn:
            row = conn.execute("SELECT * FROM chunks WHERE chunk_id = ?", (chunk_id,)).fetchone()
            
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Chunk '{chunk_id}' not found."
            )
            
        return dict(row)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve chunk: {e}"
        )

@app.post(
    "/packs/{pack_id}/enable",
    response_model=Pack,
    dependencies=[Depends(require_write_access)],
)
def enable_pack(pack_id: str):
    """Enables a specific pack by ID."""
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        pack = manager.registry.enable_pack(pack_id)
        return pack
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(ve)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to enable pack: {e}"
        )

@app.post(
    "/packs/{pack_id}/disable",
    response_model=Pack,
    dependencies=[Depends(require_write_access)],
)
def disable_pack(pack_id: str):
    """Disables a specific pack by ID."""
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        pack = manager.registry.disable_pack(pack_id)
        return pack
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(ve)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to disable pack: {e}"
        )

@app.post(
    "/project/ingest",
    response_model=ProjectIngestResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_write_access)],
)
def project_ingest_endpoint(body: ProjectIngestRequest):
    """Ingests a code project directory into the knowledge base as private_project."""
    target_path = require_allowed_path(body.path)
    if not target_path.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Path does not exist: {body.path}"
        )
        
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        chunks_inserted = manager.ingest_path(target_path, pack_id=body.project, source_type="private_project")
        return {
            "status": "success",
            "path": str(target_path),
            "project": body.project,
            "chunks_inserted": chunks_inserted
        }
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest project: {e}"
        )

@app.post("/packs/build", dependencies=[Depends(require_write_access)])
def build_pack_endpoint(body: PackBuildRequest):
    """Compiles a documentation source directory into a self-contained pack."""
    target_dir = require_allowed_path(body.source_dir)
    if not target_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Source directory does not exist: {body.source_dir}"
        )
        
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        pack_path = manager.build_pack(
            pack_id=body.pack_id,
            source_dir=target_dir,
            name=body.name,
            domain=body.domain,
            description=body.description
        )
        return {"status": "success", "path": str(pack_path)}
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Build failed: {e}"
        )

@app.post("/packs/export", dependencies=[Depends(require_write_access)])
def export_pack_endpoint(body: PackExportRequest):
    """Bundles an installed pack directory into a tarball archive."""
    output_path = (
        require_allowed_path(body.output_path)
        if body.output_path
        else None
    )
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        archive_path = manager.export_pack(body.pack_id, output_path=output_path)
        return {"status": "success", "archive_path": str(archive_path)}
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except FileNotFoundError as fnf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(fnf)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Export failed: {e}"
        )

@app.post("/packs/import", dependencies=[Depends(require_write_access)])
def import_pack_endpoint(body: PackImportRequest):
    """Decompresses and registers a pack archive into the local library."""
    archive_path = require_allowed_path(body.archive_path)
    if not archive_path.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Archive file does not exist: {body.archive_path}"
        )
        
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        pack_path = manager.import_pack(archive_path)
        return {"status": "success", "path": str(pack_path)}
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Import failed: {e}"
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
