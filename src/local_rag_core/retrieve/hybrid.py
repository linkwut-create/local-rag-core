from pathlib import Path

from local_rag_core.config import (
    ALLOW_MODEL_DOWNLOAD,
    DB_PATH,
    DEVICE,
    EMBEDDING_MODEL,
    RERANK_MODEL,
    ZVEC_DIR,
)
from local_rag_core.embeddings.base import Embedder
from local_rag_core.embeddings.bge_m3 import BgeM3Embedder
from local_rag_core.retrieve.keyword import retrieve_keyword
from local_rag_core.retrieve.ranking import merge_and_rank
from local_rag_core.retrieve.rerank import BgeReranker
from local_rag_core.retrieve.router import QueryRouter
from local_rag_core.retrieve.semantic import retrieve_semantic
from local_rag_core.schemas import SearchResult
from local_rag_core.vector.base import VectorStore
from local_rag_core.vector.zvec_store import ZvecStore


class RetrieverService:
    """RetrieverService coordinates hybrid, semantic, and keyword searches across local storage."""
    
    def __init__(
        self,
        db_path: Path = DB_PATH,
        vector_store: VectorStore | None = None,
        embedder: Embedder | None = None,
        reranker: BgeReranker | None = None
    ):
        self.db_path = db_path
        vector_dir = (
            ZVEC_DIR
            if db_path == DB_PATH
            else db_path.parent / f"{db_path.stem}.zvec"
        )
        self.vector_store = vector_store or ZvecStore(base_dir=vector_dir)
        self.embedder = embedder or BgeM3Embedder(
            model_name=EMBEDDING_MODEL,
            device=DEVICE,
            allow_download=ALLOW_MODEL_DOWNLOAD,
        )
        self.reranker = reranker or BgeReranker(
            model_name=RERANK_MODEL,
            allow_download=ALLOW_MODEL_DOWNLOAD,
        )
        self.router = QueryRouter(db_path=self.db_path, embedder=self.embedder)

    def search(
        self,
        query: str,
        limit: int = 8,
        mode: str = "hybrid",
        scope_private: bool = True,
        scope_packs: list[str] | None = None,
        rerank: str = "none"
    ) -> list[SearchResult]:
        """Performs search across the knowledge library based on the selected mode and reranking options."""
        if scope_packs is None:
            routed = self.router.route_query(query)
            if routed:
                scope_packs = routed
        if mode == "keyword":
            return retrieve_keyword(
                db_path=self.db_path,
                query=query,
                limit=limit,
                scope_private=scope_private,
                scope_packs=scope_packs
            )
        elif mode == "semantic":
            return retrieve_semantic(
                db_path=self.db_path,
                vector_store=self.vector_store,
                embedder=self.embedder,
                query=query,
                limit=limit,
                scope_private=scope_private,
                scope_packs=scope_packs
            )
        else: # "hybrid"
            # Gather larger candidate pools for merging
            recall_limit = max(limit * 2, 30)
            
            keyword_candidates = retrieve_keyword(
                db_path=self.db_path,
                query=query,
                limit=recall_limit,
                scope_private=scope_private,
                scope_packs=scope_packs
            )
            
            semantic_candidates = retrieve_semantic(
                db_path=self.db_path,
                vector_store=self.vector_store,
                embedder=self.embedder,
                query=query,
                limit=recall_limit,
                scope_private=scope_private,
                scope_packs=scope_packs
            )
            
            if rerank == "bge":
                # For reranking, retrieve up to 30 candidates from hybrid retrieval first
                hybrid_candidates = merge_and_rank(
                    keyword_results=keyword_candidates,
                    semantic_results=semantic_candidates,
                    limit=30
                )
                
                if not hybrid_candidates:
                    return []
                    
                # Rerank candidates in place
                reranked = self.reranker.rerank(query, hybrid_candidates)
                
                # Combine scores: final_score = rerank_score * 0.7 + hybrid_score * 0.3
                for res in reranked:
                    boost = 0.10 if res.source_type in ("private", "private_project") else 0.00
                    hybrid_score = res.semantic_score * 0.7 + res.keyword_score * 0.3 + boost
                    res.score = res.rerank_score * 0.7 + hybrid_score * 0.3
                    
                # Re-sort descending by the combined score
                reranked.sort(key=lambda x: x.score, reverse=True)
                return reranked[:limit]
            else:
                return merge_and_rank(
                    keyword_results=keyword_candidates,
                    semantic_results=semantic_candidates,
                    limit=limit
                )
