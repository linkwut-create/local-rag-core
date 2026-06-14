import re
from abc import ABC, abstractmethod

from local_rag_core.schemas import SearchResult


class Reranker(ABC):
    """Abstract base class representing a cross-encoder reranker."""
    
    @abstractmethod
    def rerank(self, query: str, candidates: list[SearchResult]) -> list[SearchResult]:
        """Re-scores and re-orders search result candidates based on cross-encoder similarity."""
        pass


class BgeReranker(Reranker):
    """BgeReranker uses FlagEmbedding for cross-encoder reranking, with a word-overlap fallback."""
    
    def __init__(
        self,
        model_name: str = "BAAI/bge-reranker-large",
        force_mock: bool = False,
        allow_download: bool = False,
    ):
        self.model_name = model_name
        self.force_mock = force_mock
        self.allow_download = allow_download
        self.model = None
        
        if not force_mock:
            try:
                # Try importing FlagEmbedding for BGE reranker
                from FlagEmbedding import FlagReranker
                self.FlagRerankerClass = FlagReranker
            except ImportError:
                self.force_mock = True

    def _lazy_load(self) -> None:
        if self.model is None and not self.force_mock:
            try:
                model_path = self.model_name
                if not self.allow_download:
                    from huggingface_hub import snapshot_download

                    model_path = snapshot_download(
                        repo_id=self.model_name,
                        local_files_only=True,
                    )
                self.model = self.FlagRerankerClass(
                    model_path,
                    use_fp16=False,
                )
            except Exception as e:
                print(f"Warning: Failed to load BGE Reranker model ({e}). Falling back to mock reranking.")
                self.force_mock = True

    def _mock_rerank(self, query: str, candidates: list[SearchResult]) -> list[SearchResult]:
        """Performs a deterministic mock reranking based on query-candidate word overlap."""
        query_words = set(re.findall(r'\w+', query.lower()))
        if not query_words:
            return candidates
            
        for cand in candidates:
            cand_words = set(re.findall(r'\w+', cand.text.lower()))
            overlap = len(query_words.intersection(cand_words))
            
            # Compute a score in [0.0, 1.0] range
            score = overlap / len(query_words)
            cand.score = score
            cand.rerank_score = score
            
        # Re-sort candidates descending by rerank score
        candidates.sort(key=lambda x: x.score, reverse=True)
        return candidates

    def rerank(self, query: str, candidates: list[SearchResult]) -> list[SearchResult]:
        if not candidates:
            return []
            
        self._lazy_load()
        if self.force_mock:
            return self._mock_rerank(query, candidates)
            
        # BGE Reranker computes pairs: [(query, doc_text), ...]
        pairs = [(query, cand.text) for cand in candidates]
        scores = self.model.compute_score(pairs)
        
        # If score is a single float scalar, handle it
        if isinstance(scores, float):
            scores = [scores]
            
        for cand, raw_score in zip(candidates, scores):
            # Map raw logit scores to sigmoid [0, 1] range for standardization
            math_exp = 2.718281828459045 ** -raw_score
            sig_score = 1.0 / (1.0 + math_exp)
            cand.score = sig_score
            cand.rerank_score = sig_score
            
        # Re-sort descending by score
        candidates.sort(key=lambda x: x.score, reverse=True)
        return candidates
