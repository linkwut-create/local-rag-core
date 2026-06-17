from local_rag_core.retrieve.rerank import BgeReranker
from local_rag_core.schemas import SearchResult


def test_reranker_interface():
    # Load reranker in mock mode
    reranker = BgeReranker(force_mock=True)
    
    # Define candidates
    cand1 = SearchResult(
        chunk_id="pack_1:chunk_1",
        source_type="pack",
        pack_id="pack_1",
        title="Python Guide",
        score=0.2,
        text="Python is a high-level programming language using indentation."
    )
    
    cand2 = SearchResult(
        chunk_id="pack_1:chunk_2",
        source_type="pack",
        pack_id="pack_1",
        title="FastAPI Guide",
        score=0.8,
        text="FastAPI is a python web framework that handles background tasks using background workers."
    )
    
    candidates = [cand1, cand2]
    
    # Query has word overlap with FastAPI guide but not Python guide
    query = "background tasks workers"
    results = reranker.rerank(query, candidates)
    
    assert len(results) == 2
    # The first candidate should now be the FastAPI guide (cand2) because of more word overlap
    assert results[0].chunk_id == "pack_1:chunk_2"
    assert results[0].rerank_score > 0.0
    assert results[0].title == "FastAPI Guide" # Metadata preserved
    
    # Query with no overlap
    results_no_overlap = reranker.rerank("java ruby scala", [cand1, cand2])
    assert len(results_no_overlap) == 2
    # All scores should be 0.0 since there's zero word overlap
    assert results_no_overlap[0].rerank_score == 0.0
    assert results_no_overlap[1].rerank_score == 0.0


def test_reranker_loads_model_from_local_cache_by_default(monkeypatch):
    model_calls = []

    def fake_loader(model_name, **kwargs):
        model_calls.append((model_name, kwargs))
        return None

    monkeypatch.setattr(
        "local_rag_core.models.resolver.load_cross_encoder",
        fake_loader,
    )

    reranker = BgeReranker(force_mock=True)
    reranker.force_mock = False

    reranker._lazy_load()

    assert model_calls == [
        ("BAAI/bge-reranker-large", {"local_files_only": True})
    ]
