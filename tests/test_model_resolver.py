from __future__ import annotations

import shutil
import sys
import tempfile
import types
from pathlib import Path

import pytest

import local_rag_core.config
from local_rag_core.models import resolver
from local_rag_core.models.resolver import (
    ModelSource,
    is_modelscope_available,
    load_cross_encoder,
    load_sentence_transformer,
    resolve_model_source,
)


@pytest.fixture(autouse=True)
def _reset_config(monkeypatch):
    """Reset config env-derived values before each test."""
    monkeypatch.setattr(local_rag_core.config, "LOCAL_RAG_MODEL_SOURCE", "auto")
    monkeypatch.setattr(local_rag_core.config, "USE_MODELSCOPE", False)
    monkeypatch.setattr(local_rag_core.config, "LOCAL_RAG_MODEL_CACHE", None)


@pytest.fixture(autouse=True)
def _fake_sentence_transformers_module(monkeypatch):
    """Let resolver unit tests patch sentence-transformers without installing it."""
    module = types.ModuleType("sentence_transformers")

    class MissingSentenceTransformer:
        def __init__(self, *args, **kwargs):
            raise AssertionError("test should monkeypatch SentenceTransformer")

    class MissingCrossEncoder:
        def __init__(self, *args, **kwargs):
            raise AssertionError("test should monkeypatch CrossEncoder")

    module.SentenceTransformer = MissingSentenceTransformer
    module.CrossEncoder = MissingCrossEncoder
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)


def test_resolve_source_defaults_to_auto():
    assert resolve_model_source() == ModelSource.AUTO


def test_resolve_source_from_env_modelscope(monkeypatch):
    monkeypatch.setattr(local_rag_core.config, "LOCAL_RAG_MODEL_SOURCE", "modelscope")
    assert resolve_model_source() == ModelSource.MODELSCOPE


def test_resolve_source_from_env_huggingface(monkeypatch):
    monkeypatch.setattr(local_rag_core.config, "LOCAL_RAG_MODEL_SOURCE", "huggingface")
    assert resolve_model_source() == ModelSource.HUGGINGFACE


def test_resolve_source_from_use_modelscope_true(monkeypatch):
    monkeypatch.setattr(local_rag_core.config, "USE_MODELSCOPE", True)
    assert resolve_model_source() == ModelSource.MODELSCOPE


def test_local_rag_model_source_takes_precedence_over_use_modelscope(monkeypatch):
    monkeypatch.setattr(local_rag_core.config, "LOCAL_RAG_MODEL_SOURCE", "huggingface")
    monkeypatch.setattr(local_rag_core.config, "USE_MODELSCOPE", True)
    assert resolve_model_source() == ModelSource.HUGGINGFACE


def test_resolve_source_invalid_fallback_to_auto(monkeypatch):
    monkeypatch.setattr(local_rag_core.config, "LOCAL_RAG_MODEL_SOURCE", "unknown")
    assert resolve_model_source() == ModelSource.AUTO


def test_is_modelscope_available_without_package():
    # In this environment modelscope is not installed by default.
    assert is_modelscope_available() is False


def test_load_sentence_transformer_hf_when_modelscope_unavailable(monkeypatch):
    calls = []

    class FakeST:
        def __init__(self, model_name, **kwargs):
            calls.append((model_name, kwargs))

    monkeypatch.setattr("sentence_transformers.SentenceTransformer", FakeST)
    monkeypatch.setattr(resolver, "is_modelscope_available", lambda: False)

    load_sentence_transformer("BAAI/bge-m3", local_files_only=True)

    assert calls == [
        (
            "BAAI/bge-m3",
            {"device": "cpu", "local_files_only": True, "trust_remote_code": False},
        )
    ]


def test_load_sentence_transformer_modelscope_when_configured(monkeypatch):
    calls = []

    class FakeST:
        def __init__(self, model_name, **kwargs):
            calls.append((model_name, kwargs))

    def fake_snapshot(model_name, cache_dir, local_files_only):
        return f"/fake/modelscope/{model_name}"

    monkeypatch.setattr("sentence_transformers.SentenceTransformer", FakeST)
    monkeypatch.setattr(resolver, "is_modelscope_available", lambda: True)
    monkeypatch.setattr(resolver, "_modelscope_snapshot_download", fake_snapshot)
    monkeypatch.setattr(local_rag_core.config, "LOCAL_RAG_MODEL_SOURCE", "modelscope")

    load_sentence_transformer("BAAI/bge-m3", local_files_only=False)

    assert calls == [
        ("/fake/modelscope/BAAI/bge-m3", {"device": "cpu", "trust_remote_code": False})
    ]


def test_load_sentence_transformer_auto_fallback_to_hf(monkeypatch):
    st_calls = []
    snapshot_calls = []

    class FakeST:
        def __init__(self, model_name, **kwargs):
            st_calls.append((model_name, kwargs))

    def failing_snapshot(model_name, cache_dir, local_files_only):
        snapshot_calls.append((model_name, local_files_only))
        raise RuntimeError("ModelScope unreachable")

    monkeypatch.setattr("sentence_transformers.SentenceTransformer", FakeST)
    monkeypatch.setattr(resolver, "is_modelscope_available", lambda: True)
    monkeypatch.setattr(resolver, "_modelscope_snapshot_download", failing_snapshot)

    load_sentence_transformer("BAAI/bge-m3", local_files_only=True)

    assert snapshot_calls == [("BAAI/bge-m3", True)]
    assert st_calls == [
        (
            "BAAI/bge-m3",
            {"device": "cpu", "local_files_only": True, "trust_remote_code": False},
        )
    ]


def test_load_sentence_transformer_forces_modelscope_error(monkeypatch):
    def failing_snapshot(model_name, cache_dir, local_files_only):
        raise RuntimeError("ModelScope unreachable")

    monkeypatch.setattr(resolver, "is_modelscope_available", lambda: True)
    monkeypatch.setattr(resolver, "_modelscope_snapshot_download", failing_snapshot)
    monkeypatch.setattr(local_rag_core.config, "LOCAL_RAG_MODEL_SOURCE", "modelscope")

    with pytest.raises(RuntimeError, match="ModelScope unreachable"):
        load_sentence_transformer("BAAI/bge-m3", local_files_only=True)


def test_load_cross_encoder_passes_local_files_only(monkeypatch):
    calls = []

    class FakeCE:
        def __init__(self, model_name, **kwargs):
            calls.append((model_name, kwargs))

    monkeypatch.setattr("sentence_transformers.CrossEncoder", FakeCE)
    monkeypatch.setattr(resolver, "is_modelscope_available", lambda: False)

    load_cross_encoder("BAAI/bge-reranker-large", local_files_only=True)

    assert calls == [
        (
            "BAAI/bge-reranker-large",
            {"local_files_only": True, "trust_remote_code": False},
        )
    ]


def test_load_sentence_transformer_uses_custom_cache_dir(monkeypatch):
    calls = []

    class FakeST:
        def __init__(self, model_name, **kwargs):
            calls.append((model_name, kwargs))

    cache_root = tempfile.mkdtemp(dir=str(Path(__file__).resolve().parent))
    try:
        monkeypatch.setattr("sentence_transformers.SentenceTransformer", FakeST)
        monkeypatch.setattr(resolver, "is_modelscope_available", lambda: False)
        monkeypatch.setattr(
            local_rag_core.config,
            "LOCAL_RAG_MODEL_CACHE",
            cache_root,
        )

        load_sentence_transformer("BAAI/bge-m3", local_files_only=True)

        assert len(calls) == 1
        _, kwargs = calls[0]
        assert kwargs["local_files_only"] is True
        assert kwargs["cache_folder"] == str(Path(cache_root) / "huggingface")
        assert kwargs["device"] == "cpu"
        assert kwargs["trust_remote_code"] is False
        assert (Path(cache_root) / "huggingface").exists()
    finally:
        shutil.rmtree(cache_root, ignore_errors=True)
