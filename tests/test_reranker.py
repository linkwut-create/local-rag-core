import sys
from types import SimpleNamespace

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
    cache_calls = []
    model_calls = []

    def fake_snapshot_download(**kwargs):
        cache_calls.append(kwargs)
        return "C:/models/bge-reranker-large"

    class FakeFlagReranker:
        def __init__(self, model_path, **kwargs):
            model_calls.append((model_path, kwargs))

    monkeypatch.setitem(
        sys.modules,
        "huggingface_hub",
        SimpleNamespace(snapshot_download=fake_snapshot_download),
    )
    reranker = BgeReranker(force_mock=True)
    reranker.force_mock = False
    reranker.FlagRerankerClass = FakeFlagReranker

    reranker._lazy_load()

    assert cache_calls == [
        {
            "repo_id": "BAAI/bge-reranker-large",
            "local_files_only": True,
        }
    ]
    assert model_calls == [
        ("C:/models/bge-reranker-large", {"use_fp16": False})
    ]
