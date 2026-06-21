from local_rag_core.embeddings.bge_m3 import BgeM3Embedder


class FakeVector:
    def tolist(self):
        return [1.0, 0.0]


class FakeSentenceTransformer:
    def __init__(self, model_name, **kwargs):
        self.model_name = model_name
        self.kwargs = kwargs

    def encode(self, text, normalize_embeddings):
        return FakeVector()


def test_embedder_loads_model_from_local_cache_by_default(monkeypatch):
    calls = []

    def fake_loader(model_name, **kwargs):
        calls.append((model_name, kwargs))
        return FakeSentenceTransformer(model_name, **kwargs)

    monkeypatch.setattr(
        "local_rag_core.models.resolver.load_sentence_transformer",
        fake_loader,
    )

    embedder = BgeM3Embedder(force_mock=True)
    embedder.force_mock = False

    assert embedder.embed_query("local only") == [1.0, 0.0]
    assert calls == [
        (
            "BAAI/bge-m3",
            {"device": "cpu", "local_files_only": True},
        )
    ]


# --- SYS.4A preflight tests (no model download required) ---


def _patch_embedding_config(monkeypatch, value: str):
    """Helper: patch LOCAL_RAG_EMBEDDING_BACKEND in config module."""
    import local_rag_core.config
    monkeypatch.setattr(local_rag_core.config, "LOCAL_RAG_EMBEDDING_BACKEND", value)


def test_embedding_backend_reports_mock_by_default(monkeypatch):
    """When config is 'mock', health and BgeM3Embedder report mock."""
    from local_rag_core.diagnostics import get_system_status

    _patch_embedding_config(monkeypatch, "mock")

    # Health reports mock
    result = get_system_status(db_path="nonexistent_for_test.sqlite")
    assert result["embedding_backend"] == "mock"

    # BgeM3Embedder(nomock) with mock config → force_mock becomes True
    embedder = BgeM3Embedder()
    assert embedder.force_mock is True
    vec = embedder.embed_query("test query")
    assert len(vec) == 1024
    assert all(-1.0 <= v <= 1.0 for v in vec)


def test_embedding_backend_config_accepts_mock_override(monkeypatch):
    """LOCAL_RAG_EMBEDDING_BACKEND=mock forces mock even if ST is installed."""
    _patch_embedding_config(monkeypatch, "mock")
    embedder = BgeM3Embedder()
    assert embedder.force_mock is True
    vec = embedder.embed_query("any query")
    assert len(vec) == 1024


def test_embedding_backend_config_accepts_bge_m3(monkeypatch):
    """LOCAL_RAG_EMBEDDING_BACKEND=bge-m3 with ST available produces real vectors."""
    _patch_embedding_config(monkeypatch, "bge-m3")
    embedder = BgeM3Embedder()
    monkeypatch.setattr(
        "local_rag_core.models.resolver.load_sentence_transformer",
        lambda model_name, **kwargs: FakeSentenceTransformer(model_name),
    )
    embedder.force_mock = False
    vec = embedder.embed_query("real query")
    assert vec == [1.0, 0.0]


def test_embedding_fallback_is_explicit():
    """force_mock is clearly accessible and produces deterministic vectors."""
    embedder = BgeM3Embedder(force_mock=True)
    assert embedder.force_mock is True

    # Mock vectors are deterministic for the same input
    v1 = embedder._generate_mock_vector("hello world")
    v2 = embedder._generate_mock_vector("hello world")
    assert v1 == v2

    # Different inputs produce different vectors
    v3 = embedder._generate_mock_vector("different text")
    assert v1 != v3


def test_health_reports_embedding_backend_clearly(monkeypatch):
    """rag health output clearly labels the embedding backend in all 3 modes."""
    import local_rag_core.diagnostics as diag

    monkeypatch.setattr(diag, "_dependency_available", lambda module_name: True)
    get_system_status = diag.get_system_status

    _patch_embedding_config(monkeypatch, "mock")
    result = get_system_status(db_path="nonexistent_for_test.sqlite")
    assert result["embedding_backend"] == "mock"

    _patch_embedding_config(monkeypatch, "bge-m3")
    result = get_system_status(db_path="nonexistent_for_test.sqlite")
    assert result["embedding_backend"] == "bge-m3"

    _patch_embedding_config(monkeypatch, "auto")
    result = get_system_status(db_path="nonexistent_for_test.sqlite")
    assert result["embedding_backend"] in ("mock", "bge-m3")
