from pathlib import Path

from local_rag_core.db.fts import search_keyword
from local_rag_core.schemas import SearchResult


def retrieve_keyword(
    db_path: Path,
    query: str,
    limit: int = 8,
    scope_private: bool = True,
    scope_packs: list[str] | None = None
) -> list[SearchResult]:
    """Retrieves chunks using keyword-based SQLite FTS5 search."""
    return search_keyword(
        db_path=db_path,
        query=query,
        limit=limit,
        scope_private=scope_private,
        scope_packs=scope_packs
    )
