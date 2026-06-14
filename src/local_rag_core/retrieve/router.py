from pathlib import Path
from typing import Any

from local_rag_core.db.sqlite import db_session
from local_rag_core.embeddings.base import Embedder


class QueryRouter:
    """QueryRouter routes searches to relevant packs based on metadata match."""
    
    def __init__(self, db_path: Path, embedder: Embedder):
        self.db_path = db_path
        self.embedder = embedder
        self._pack_embeddings_cache: dict[str, list[float]] = {}
        self._pack_texts_cache: dict[str, str] = {}

    def _get_enabled_packs(self) -> list[dict[str, Any]]:
        """Fetches all enabled packs from the SQLite registry."""
        packs = []
        try:
            with db_session(self.db_path) as conn:
                rows = conn.execute(
                    "SELECT pack_id, name, domain, description FROM packs WHERE status = 'enabled' AND source_type = 'pack'"
                ).fetchall()
                for r in rows:
                    packs.append(dict(r))
        except Exception:
            pass
        return packs

    def route_query(self, query: str, threshold: float = 0.35) -> list[str]:
        """Routes the query to a list of relevant pack_ids based on semantic and keyword overlap."""
        packs = self._get_enabled_packs()
        if not packs:
            return []

        query_words = set(query.lower().split())
        routed_packs = set()
        
        pack_texts = []
        pack_ids = []
        for p in packs:
            pack_id = p["pack_id"]
            name = (p["name"] or "").lower()
            domain = (p["domain"] or "").lower()
            
            # 1. Simple keyword heuristic: domain or name contains query word
            name_words = set(name.replace("_", " ").replace("-", " ").split())
            domain_words = set(domain.replace("_", " ").replace("-", " ").split())
            if query_words.intersection(name_words) or query_words.intersection(domain_words):
                routed_packs.add(pack_id)
                continue
                
            # Construct representation for semantic routing
            rep = f"name: {p['name'] or ''}. domain: {p['domain'] or ''}. description: {p['description'] or ''}."
            
            # Check if representation has changed or is not cached
            if self._pack_texts_cache.get(pack_id) != rep:
                self._pack_texts_cache[pack_id] = rep
                emb = self.embedder.embed_query(rep)
                self._pack_embeddings_cache[pack_id] = emb
                
            pack_ids.append(pack_id)
            pack_texts.append(rep)

        if not pack_ids:
            return list(routed_packs)

        # 2. Semantic similarity (cosine similarity)
        query_vec = self.embedder.embed_query(query)
        q_norm = sum(x * x for x in query_vec) ** 0.5
        if q_norm == 0:
            return list(routed_packs)

        for pid in pack_ids:
            p_vec = self._pack_embeddings_cache[pid]
            p_norm = sum(x * x for x in p_vec) ** 0.5
            if p_norm == 0:
                continue
            dot_prod = sum(q * p for q, p in zip(query_vec, p_vec))
            similarity = dot_prod / (q_norm * p_norm)
            if similarity >= threshold:
                routed_packs.add(pid)

        return list(routed_packs)
