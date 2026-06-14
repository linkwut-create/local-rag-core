
from fastmcp import FastMCP

from local_rag_core.config import DB_PATH
from local_rag_core.db.sqlite import db_session, init_db
from local_rag_core.packs.manager import PackManager
from local_rag_core.retrieve.hybrid import RetrieverService

# Initialize the FastMCP app
mcp = FastMCP("local-rag-core")

@mcp.tool(name="kb.health")
def kb_health() -> dict:
    """Checks the health of the database and indexing systems.
    
    Returns:
        dict: Health status and counts of registered packs, chunks, and logs.
    """
    try:
        init_db(DB_PATH)
        with db_session(DB_PATH) as conn:
            pack_count = conn.execute("SELECT count(*) as count FROM packs").fetchone()["count"]
            chunk_count = conn.execute("SELECT count(*) as count FROM chunks").fetchone()["count"]
            audit_count = conn.execute("SELECT count(*) as count FROM audit_log").fetchone()["count"]
            
        return {
            "status": "OK",
            "db_path": str(DB_PATH),
            "registered_packs": pack_count,
            "indexed_chunks": chunk_count,
            "audit_log_records": audit_count
        }
    except Exception as e:
        return {
            "status": "ERROR",
            "error": str(e)
        }

@mcp.tool(name="kb.list_packs")
def kb_list_packs() -> list[dict]:
    """Lists all registered documentation packs and private knowledge bases.
    
    Returns:
        List[dict]: A list of packs with their ID, name, source type, status, and metadata.
    """
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        packs = manager.registry.list_packs()
        return [p.model_dump() for p in packs]
    except Exception as e:
        # Re-raise or return error dict
        raise RuntimeError(f"Failed to list packs: {e}")

@mcp.tool(name="kb.search")
def kb_search(
    query: str,
    limit: int = 8,
    mode: str = "hybrid",
    no_private: bool = False,
    scope_packs: list[str] | None = None,
    rerank: str = "none"
) -> list[dict]:
    """Performs a hybrid, semantic, or keyword search across the knowledge library.
    
    Args:
        query (str): The search query.
        limit (int, optional): Maximum results to return. Defaults to 8.
        mode (str, optional): Search mode ('hybrid', 'semantic', or 'keyword'). Defaults to 'hybrid'.
        no_private (bool, optional): Exclude private files from search. Defaults to False.
        scope_packs (List[str], optional): Limit search to these pack IDs. Defaults to None.
        rerank (str, optional): Rerank mode ('none' or 'bge'). Defaults to 'none'.
        
    Returns:
        List[dict]: A list of search result matches containing text snippets and scores.
    """
    if mode not in ("hybrid", "semantic", "keyword"):
        raise ValueError("mode must be 'hybrid', 'semantic', or 'keyword'")
    if rerank not in ("none", "bge"):
        raise ValueError("rerank must be 'none' or 'bge'")
        
    try:
        init_db(DB_PATH)
        retriever = RetrieverService(db_path=DB_PATH)
        results = retriever.search(
            query=query,
            limit=limit,
            mode=mode,
            scope_private=not no_private,
            scope_packs=scope_packs,
            rerank=rerank
        )
        return [r.model_dump() for r in results]
    except Exception as e:
        raise RuntimeError(f"Search failed: {e}")

@mcp.tool(name="kb.get_chunk")
def kb_get_chunk(chunk_id: str) -> dict:
    """Retrieves full details and text contents of a single chunk by ID.
    
    Args:
        chunk_id (str): Unique chunk ID.
        
    Returns:
        dict: Full chunk database row metadata and text content.
    """
    try:
        init_db(DB_PATH)
        with db_session(DB_PATH) as conn:
            row = conn.execute("SELECT * FROM chunks WHERE chunk_id = ?", (chunk_id,)).fetchone()
            
        if not row:
            raise ValueError(f"Chunk '{chunk_id}' not found.")
            
        return dict(row)
    except Exception as e:
        raise RuntimeError(f"Failed to retrieve chunk: {e}")

if __name__ == "__main__":
    # If run directly, start the stdio server
    mcp.run()
