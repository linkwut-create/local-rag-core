
from local_rag_core.schemas import SearchResult


def merge_and_rank(
    keyword_results: list[SearchResult],
    semantic_results: list[SearchResult],
    limit: int = 8
) -> list[SearchResult]:
    """Merges keyword and semantic search results, normalizes scores, and applies boosts."""
    
    # 1. Normalize keyword scores to [0, 1] using min-max scaling to balance with cosine similarity
    kw_scores = [r.score for r in keyword_results]
    if kw_scores:
        min_kw = min(kw_scores)
        max_kw = max(kw_scores)
        kw_range = max_kw - min_kw
    else:
        min_kw, max_kw, kw_range = 0.0, 0.0, 0.0

    # 2. Collect all unique chunks into a mapping
    merged: dict[str, SearchResult] = {}
    
    # Process keyword results
    for res in keyword_results:
        # Normalize score
        norm_kw = (res.score - min_kw) / kw_range if kw_range > 0 else (1.0 if max_kw > 0 else 0.0)
        
        # Keep copy of original object
        res_copy = res.model_copy()
        res_copy.keyword_score = norm_kw
        res_copy.semantic_score = 0.0
        merged[res.chunk_id] = res_copy
        
    # Process semantic results
    for res in semantic_results:
        if res.chunk_id in merged:
            merged[res.chunk_id].semantic_score = res.score
        else:
            res_copy = res.model_copy()
            res_copy.semantic_score = res.score
            res_copy.keyword_score = 0.0
            merged[res.chunk_id] = res_copy

    # 3. Calculate final score using the hybrid formula:
    # final_score = semantic_score * 0.7 + keyword_score * 0.3 + source_boost
    final_results: list[SearchResult] = []
    for chunk_id, res in merged.items():
        semantic_w = res.semantic_score * 0.7
        keyword_w = res.keyword_score * 0.3
        
        # Apply source boost (+0.10 for private/project files; source code gets no boost)
        boost = 0.10 if res.source_type in ("private", "private_project") else 0.00
        
        res.score = semantic_w + keyword_w + boost
        final_results.append(res)
        
    # Sort by final score descending
    final_results.sort(key=lambda x: x.score, reverse=True)
    return final_results[:limit]
