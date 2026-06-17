import re
from pathlib import Path

from local_rag_core.db.sqlite import db_session
from local_rag_core.schemas import Chunk, SearchResult


def store_chunks(db_path: Path, chunks: list[Chunk]) -> int:
    """Stores multiple chunks in a single transaction in both the chunks table and chunk_fts index."""
    inserted = 0
    with db_session(db_path) as conn:
        for chunk in chunks:
            # 1. Insert into chunks table with INSERT OR IGNORE for deduplication
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO chunks (
                    chunk_id, pack_id, source_type, title, text, source_path,
                    url, page, section, language, token_count, checksum, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    chunk.chunk_id,
                    chunk.pack_id,
                    chunk.source_type,
                    chunk.title,
                    chunk.text,
                    chunk.source_path,
                    chunk.url,
                    chunk.page,
                    chunk.section,
                    chunk.language,
                    chunk.token_count,
                    chunk.checksum,
                    chunk.created_at
                )
            )
            
            # If the row was actually inserted (and not ignored due to checksum collision),
            # populate the FTS5 virtual table
            if cursor.rowcount > 0:
                conn.execute(
                    """
                    INSERT INTO chunk_fts (chunk_id, title, text, section, pack_id, source_type)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk.chunk_id,
                        chunk.title,
                        chunk.text,
                        chunk.section,
                        chunk.pack_id,
                        chunk.source_type
                    )
                )
                inserted += 1
    return inserted


def delete_chunks(db_path: Path, chunk_ids: list[str]) -> None:
    """Delete chunks and their FTS rows in one transaction."""
    if not chunk_ids:
        return
    with db_session(db_path) as conn:
        for start in range(0, len(chunk_ids), 500):
            batch = chunk_ids[start:start + 500]
            placeholders = ",".join("?" for _ in batch)
            conn.execute(
                f"DELETE FROM chunk_fts WHERE chunk_id IN ({placeholders})",
                batch,
            )
            conn.execute(
                f"DELETE FROM chunks WHERE chunk_id IN ({placeholders})",
                batch,
            )


def delete_pack_chunks(db_path: Path, pack_id: str) -> None:
    """Delete all normal and orphaned FTS rows belonging to a pack."""
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM chunk_fts WHERE pack_id = ?", (pack_id,))
        conn.execute("DELETE FROM chunks WHERE pack_id = ?", (pack_id,))

def search_keyword(
    db_path: Path,
    query: str,
    limit: int = 8,
    scope_private: bool = True,
    scope_packs: list[str] | None = None
) -> list[SearchResult]:
    """Performs a BM25 keyword search across enabled packs in the SQLite FTS5 index."""
    # Sanitize query by extracting words to prevent FTS5 syntax errors
    words = re.findall(r'\w+', query)
    if not words:
        return []
    fts_query = " ".join(words)
    
    # Base SQL query joining chunks and packs (only search enabled packs)
    sql = """
    SELECT 
        fts.chunk_id,
        c.source_type,
        c.pack_id,
        c.title,
        c.section,
        c.source_path,
        c.url,
        c.page,
        c.text,
        -bm25(chunk_fts) as score
    FROM chunk_fts fts
    JOIN chunks c ON fts.chunk_id = c.chunk_id
    JOIN packs p ON c.pack_id = p.pack_id
    WHERE chunk_fts MATCH ?
      AND p.status = 'enabled'
    """
    
    params = [fts_query]
    conditions = []
    
    # Exclude private, private_project, and source_code_index source types only when no explicit
    # pack scope is supplied and private content is disabled. If the user
    # explicitly lists a pack (even a private_project), it should be honored.
    if scope_packs is None and not scope_private:
        conditions.append("c.source_type NOT IN ('private', 'private_project', 'source_code_index')")

    # Apply pack scope filters.
    # When an explicit pack scope is given, private_project packs are treated
    # like any other pack (only included if listed). User-private notes
    # (source_type='private') are still included when scope_private is True.
    if scope_packs is not None:
        if len(scope_packs) == 0:
            if not scope_private:
                return []
            conditions.append("c.source_type = 'private'")
        else:
            placeholders = ",".join("?" for _ in scope_packs)
            if scope_private:
                conditions.append(f"(c.source_type = 'private' OR c.pack_id IN ({placeholders}))")
            else:
                conditions.append(f"c.pack_id IN ({placeholders})")
            params.extend(scope_packs)
            
    for cond in conditions:
        sql += f" AND {cond}"
        
    sql += " ORDER BY score DESC LIMIT ?"
    params.append(limit)
    
    results = []
    with db_session(db_path) as conn:
        cursor = conn.execute(sql, params)
        rows = cursor.fetchall()
        for row in rows:
            results.append(SearchResult(
                chunk_id=row["chunk_id"],
                source_type=row["source_type"],
                pack_id=row["pack_id"],
                title=row["title"],
                section=row["section"],
                score=row["score"],
                semantic_score=None,
                keyword_score=row["score"],
                source_path=row["source_path"],
                url=row["url"],
                page=row["page"],
                text=row["text"]
            ))
            
    return results
