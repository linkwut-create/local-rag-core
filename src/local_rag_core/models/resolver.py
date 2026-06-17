from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum
from pathlib import Path
from typing import Any

from local_rag_core import config as _config


class ModelSource(StrEnum):
    """Supported model download sources."""

    AUTO = "auto"
    MODELSCOPE = "modelscope"
    HUGGINGFACE = "huggingface"


def resolve_model_source() -> ModelSource:
    """Return the effective model source strategy from environment variables.

    Precedence:
      1. ``LOCAL_RAG_MODEL_SOURCE`` if it is a valid value.
      2. ``USE_MODELSCOPE=true`` -> ``MODELSCOPE``.
      3. Default -> ``AUTO``.
    """
    raw = _config.LOCAL_RAG_MODEL_SOURCE.lower()
    if raw in {ModelSource.AUTO, ModelSource.MODELSCOPE, ModelSource.HUGGINGFACE}:
        source = ModelSource(raw)
    else:
        source = ModelSource.AUTO

    if source == ModelSource.AUTO and _config.USE_MODELSCOPE:
        source = ModelSource.MODELSCOPE

    return source


def is_modelscope_available() -> bool:
    """Return True if the ``modelscope`` package is installed."""
    try:
        import modelscope  # noqa: F401
        return True
    except ImportError:
        return False


def _effective_cache_dir(subdir: str) -> str | None:
    """Return a cache subdirectory under ``LOCAL_RAG_MODEL_CACHE`` if set."""
    if not _config.LOCAL_RAG_MODEL_CACHE:
        return None
    path = Path(_config.LOCAL_RAG_MODEL_CACHE) / subdir
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


def _modelscope_snapshot_download(
    model_name: str,
    cache_dir: str | None,
    local_files_only: bool,
) -> str:
    """Download or locate a ModelScope model and return its local directory."""
    from modelscope.hub.snapshot_download import snapshot_download

    return snapshot_download(
        model_name,
        cache_dir=cache_dir,
        local_files_only=local_files_only,
    )


def _load_model(
    model_name: str,
    loader: Callable[..., Any],
    source: ModelSource,
    local_files_only: bool,
) -> Any:
    """Load a model, trying ModelScope first (when configured) and HuggingFace fallback."""
    last_error: Exception | None = None

    # Try ModelScope first if selected or in auto mode.
    if source in (ModelSource.AUTO, ModelSource.MODELSCOPE):
        if is_modelscope_available():
            try:
                cache_dir = _effective_cache_dir("modelscope")
                local_dir = _modelscope_snapshot_download(
                    model_name,
                    cache_dir=cache_dir,
                    local_files_only=local_files_only,
                )
                return loader(local_dir)
            except Exception as exc:
                last_error = exc
                if source == ModelSource.MODELSCOPE:
                    raise
        elif source == ModelSource.MODELSCOPE:
            raise RuntimeError(
                "LOCAL_RAG_MODEL_SOURCE=modelscope but modelscope package is not installed."
            )

    # Fall back to HuggingFace.
    try:
        cache_dir = _effective_cache_dir("huggingface")
        kwargs: dict[str, Any] = {"local_files_only": local_files_only}
        if cache_dir:
            kwargs["cache_folder"] = cache_dir
        return loader(model_name, **kwargs)
    except Exception as exc:
        # Preserve the original ModelScope error if HF also fails, otherwise raise HF error.
        if last_error is not None:
            raise last_error from exc
        raise


def load_sentence_transformer(
    model_name: str,
    device: str = "cpu",
    local_files_only: bool = False,
    trust_remote_code: bool = False,
    **kwargs: Any,
) -> Any:
    """Load a SentenceTransformer model, prioritizing ModelScope when configured."""
    from sentence_transformers import SentenceTransformer

    def loader(path: str, **load_kwargs: Any) -> Any:
        return SentenceTransformer(
            path,
            device=device,
            trust_remote_code=trust_remote_code,
            **load_kwargs,
            **kwargs,
        )

    return _load_model(
        model_name,
        loader,
        resolve_model_source(),
        local_files_only,
    )


def load_cross_encoder(
    model_name: str,
    local_files_only: bool = False,
    trust_remote_code: bool = False,
    **kwargs: Any,
) -> Any:
    """Load a CrossEncoder model, prioritizing ModelScope when configured."""
    from sentence_transformers import CrossEncoder

    def loader(path: str, **load_kwargs: Any) -> Any:
        return CrossEncoder(
            path,
            trust_remote_code=trust_remote_code,
            **load_kwargs,
            **kwargs,
        )

    return _load_model(
        model_name,
        loader,
        resolve_model_source(),
        local_files_only,
    )
