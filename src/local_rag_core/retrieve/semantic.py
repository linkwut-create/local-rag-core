from pathlib import Path

from local_rag_core.db.sqlite import db_session
from local_rag_core.embeddings.base import Embedder
from local_rag_core.schemas import SearchResult
from local_rag_core.vector.base import VectorStore


def retrieve_semantic(
    db_path: Path,
    vector_store: VectorStore,
    embedder: Embedder,
    query: str,
    limit: int = 8,
    scope_private: bool = True,
    scope_packs: list[str] | None = None
) -> list[SearchResult]:
    """Retrieves chunks using vector similarity search, resolving hits with SQLite metadata."""
    query_vec = embedder.embed_query(query)

    effective_scope = scope_packs
    if scope_packs is not None:
        effective_scope = list(scope_packs)
        if scope_private:
            with db_session(db_path) as conn:
                private_rows = conn.execute(
                    """
                    SELECT pack_id
                    FROM packs
                    WHERE status = 'enabled'
                      AND source_type = 'private'
                    """
                ).fetchall()
            effective_scope.extend(row["pack_id"] for row in private_rows)
        effective_scope = list(dict.fromkeys(effective_scope))
        if not effective_scope:
            return []

    # Query more candidates than the limit to allow for filtering
    candidate_limit = limit * 3
    hits = vector_store.search(
        query_vector=query_vec,
        limit=candidate_limit,
        scope_packs=effective_scope,
    )
    if not hits:
        return []
        
    hit_scores = {chunk_id: score for chunk_id, score in hits}
    chunk_ids = list(hit_scores.keys())
    
    # Fetch full chunk details from SQLite, checking that the associated pack is enabled
    placeholders = ",".join("?" for _ in chunk_ids)
    sql = f"""
    SELECT c.*, p.status 
    FROM chunks c
    JOIN packs p ON c.pack_id = p.pack_id
    WHERE c.chunk_id IN ({placeholders})
      AND p.status = 'enabled'
    """
    params = list(chunk_ids)
    
    # Only blanket-exclude private/project/code content when no explicit scope is given.
    # Explicitly listed packs (including private_project packs) are honored.
    if scope_packs is None and not scope_private:
        sql += " AND c.source_type NOT IN ('private', 'private_project', 'source_code_index')"

    results = []
    with db_session(db_path) as conn:
        cursor = conn.execute(sql, params)
        rows = cursor.fetchall()
        for row in rows:
            chunk_id = row["chunk_id"]
            score = hit_scores[chunk_id]
            results.append(SearchResult(
                chunk_id=chunk_id,
                source_type=row["source_type"],
                pack_id=row["pack_id"],
                title=row["title"],
                section=row["section"],
                score=score,
                semantic_score=score,
                keyword_score=None,
                source_path=row["source_path"],
                url=row["url"],
                page=row["page"],
                text=row["text"]
            ))
            
    # Sort results by score descending and return the top limit
    results.sort(key=lambda x: x.score, reverse=True)
    return results[:limit]
