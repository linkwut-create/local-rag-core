"""Model loading utilities with ModelScope-first fallback."""

from local_rag_core.models.resolver import (
    ModelSource,
    is_modelscope_available,
    load_cross_encoder,
    load_sentence_transformer,
    resolve_model_source,
)

__all__ = [
    "ModelSource",
    "is_modelscope_available",
    "load_cross_encoder",
    "load_sentence_transformer",
    "resolve_model_source",
]
