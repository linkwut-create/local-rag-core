from local_rag_core.embeddings.bge_m3 import BgeM3Embedder


def test_embedder_loads_model_from_local_cache_by_default():
    calls = []

    class FakeSentenceTransformer:
        def __init__(self, model_name, **kwargs):
            calls.append((model_name, kwargs))

        def encode(self, text, normalize_embeddings):
            return FakeVector()

    class FakeVector:
        def tolist(self):
            return [1.0, 0.0]

    embedder = BgeM3Embedder(force_mock=True)
    embedder.force_mock = False
    embedder.SentenceTransformerClass = FakeSentenceTransformer

    assert embedder.embed_query("local only") == [1.0, 0.0]
    assert calls == [
        (
            "BAAI/bge-m3",
            {"device": "cpu", "local_files_only": True},
        )
    ]
