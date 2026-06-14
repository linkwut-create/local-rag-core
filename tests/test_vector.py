from pathlib import Path
from types import SimpleNamespace

import local_rag_core.vector.zvec_store as zvec_store
from local_rag_core.embeddings.bge_m3 import BgeM3Embedder
from local_rag_core.vector.zvec_store import ZvecStore


def test_bge_m3_mock_embeddings():
    embedder = BgeM3Embedder(force_mock=True)
    
    # 1. Verify stable query embedding (identical text yields identical vector)
    vec1 = embedder.embed_query("test query")
    vec2 = embedder.embed_query("test query")
    assert len(vec1) == 1024
    assert vec1 == vec2

    # 2. Verify texts batch embedding
    vecs = embedder.embed_texts(["doc 1", "doc 2"])
    assert len(vecs) == 2
    assert len(vecs[0]) == 1024
    assert len(vecs[1]) == 1024
    
    # 3. Verify unit normalization (L2 norm should be approx 1.0)
    norm = sum(x*x for x in vec1) ** 0.5
    assert abs(norm - 1.0) < 1e-5

def test_zvec_store_operations(temp_dir):
    # Setup store pointing to temp directory
    store = ZvecStore(base_dir=temp_dir)
    embedder = BgeM3Embedder(force_mock=True)
    
    # Insert vectors
    doc_id_1 = "pack_x:chunk_1"
    doc_id_2 = "pack_x:chunk_2"
    doc_id_3 = "pack_y:chunk_3"
    
    vectors = [
        embedder.embed_query("FastAPI handles background tasks"),
        embedder.embed_query("React uses hooks for state management"),
        embedder.embed_query("Python is a high-level language")
    ]
    
    store.add(
        pack_id="pack_x",
        ids=[doc_id_1, doc_id_2],
        vectors=[vectors[0], vectors[1]],
        metadata=[{"section": "FastAPI"}, {"section": "React"}]
    )
    
    store.add(
        pack_id="pack_y",
        ids=[doc_id_3],
        vectors=[vectors[2]],
        metadata=[{"section": "Python"}]
    )
    
    # Search nearest to FastAPI query vector
    query_vec = embedder.embed_query("background tasks")
    results = store.search(query_vec, limit=2)
    
    # Highest similarity should be the FastAPI chunk
    assert len(results) >= 1
    assert results[0][0] == doc_id_1
    assert results[0][1] > 0.0 # positive similarity score
    
    # Test pack filtering
    results_filtered = store.search(query_vec, limit=2, scope_packs=["pack_y"])
    assert len(results_filtered) >= 1
    assert results_filtered[0][0] == doc_id_3 # Only pack_y searched

    assert store.search(query_vec, limit=2, scope_packs=[]) == []
    
    # Test deletion
    store.delete_pack("pack_x")
    results_deleted = store.search(query_vec, limit=10)
    # The pack_x chunk should be deleted, leaving only pack_y
    for res_id, _ in results_deleted:
        assert not res_id.startswith("pack_x:")


def test_zvec_backend_uses_current_query_and_upsert_api(
    temp_dir, monkeypatch
):
    calls = []

    class FakeCollection:
        def upsert(self, docs):
            calls.append(("upsert", docs))

        def optimize(self):
            calls.append(("optimize",))

        def query(self, vector_query, *, topk, output_fields):
            calls.append(("query", vector_query, topk, output_fields))
            return [
                SimpleNamespace(
                    id="storage-id",
                    score=0.75,
                    fields={"chunk_id": "pack:chunk"},
                )
            ]

        def delete(self, ids):
            calls.append(("delete", ids))

    collection = FakeCollection()

    class FakeZvec:
        class DataType:
            VECTOR_FP32 = "fp32"
            STRING = "string"

        class FieldSchema:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class VectorSchema:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class CollectionSchema:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class Doc:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class Query:
            def __init__(self, *, field_name, vector):
                self.field_name = field_name
                self.vector = vector

        @staticmethod
        def create_and_open(*, path, schema):
            calls.append(("create_and_open", path, schema))
            Path(path).mkdir()
            (Path(path) / "collection.marker").write_text(
                "created",
                encoding="utf-8",
            )
            return collection

        @staticmethod
        def open(*, path):
            calls.append(("open", path))
            return collection

    monkeypatch.setattr(zvec_store, "HAS_ZVEC", True)
    monkeypatch.setattr(zvec_store, "zvec", FakeZvec)
    store = ZvecStore(temp_dir)

    store.add("pack", ["pack:chunk"], [[1.0, 0.0]], [{}])
    store.add("pack", ["pack:chunk"], [[0.5, 0.5]], [{}])
    assert store.search([1.0, 0.0], scope_packs=["pack"]) == [
        ("pack:chunk", 0.75)
    ]
    store.delete("pack", ["pack:chunk"])

    assert [call[0] for call in calls] == [
        "create_and_open",
        "upsert",
        "optimize",
        "open",
        "upsert",
        "optimize",
        "open",
        "query",
        "open",
        "delete",
    ]
