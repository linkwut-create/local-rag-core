import os
from pathlib import Path

from dotenv import load_dotenv

# Find project root (directory containing pyproject.toml / src)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# Load environment variables from .env in project root
dotenv_path = PROJECT_ROOT / ".env"
if dotenv_path.exists():
    load_dotenv(dotenv_path)
else:
    load_dotenv()

# Resolve a path relative to PROJECT_ROOT if it is not absolute
def resolve_path(env_key: str, default: str) -> Path:
    val = os.getenv(env_key, default)
    path = Path(val)
    if not path.is_absolute():
        return (PROJECT_ROOT / path).resolve()
    return path.resolve()

# Database and file storage configurations
DB_PATH: Path = resolve_path("DB_PATH", "storage/registry.sqlite")
ZVEC_DIR: Path = resolve_path("ZVEC_DIR", "storage/zvec")
PRIVATE_KB_DIR: Path = resolve_path("PRIVATE_KB_DIR", "data/private_kb")
PACKS_DIR: Path = resolve_path("PACKS_DIR", "data/packs")

# Ensure base directories exist
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
ZVEC_DIR.mkdir(parents=True, exist_ok=True)
PRIVATE_KB_DIR.mkdir(parents=True, exist_ok=True)
PACKS_DIR.mkdir(parents=True, exist_ok=True)

# Model configuration
EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")
RERANK_MODEL: str = os.getenv(
    "RERANK_MODEL",
    "BAAI/bge-reranker-large",
)
DEVICE: str = os.getenv("DEVICE", "cpu")
ALLOW_MODEL_DOWNLOAD: bool = os.getenv(
    "ALLOW_MODEL_DOWNLOAD",
    "false",
).lower() in {"1", "true", "yes"}

# Embedding backend override: "auto", "mock", or "bge-m3"
# "auto" selects bge-m3 if sentence-transformers is installed, else mock.
LOCAL_RAG_EMBEDDING_BACKEND: str = os.getenv(
    "LOCAL_RAG_EMBEDDING_BACKEND", "auto",
).lower()

# Custom model cache directory (defaults to HuggingFace default if unset)
LOCAL_RAG_MODEL_CACHE: str | None = os.getenv("LOCAL_RAG_MODEL_CACHE") or None

# Model download source: "auto" (ModelScope first if installed, else HuggingFace),
# "modelscope", or "huggingface".
LOCAL_RAG_MODEL_SOURCE: str = os.getenv("LOCAL_RAG_MODEL_SOURCE", "auto").lower()
if LOCAL_RAG_MODEL_SOURCE not in ("auto", "modelscope", "huggingface"):
    LOCAL_RAG_MODEL_SOURCE = "auto"

# Shorthand for LOCAL_RAG_MODEL_SOURCE=modelscope.
USE_MODELSCOPE: bool = os.getenv(
    "USE_MODELSCOPE",
    "false",
).lower() in {"1", "true", "yes"}

# When false, the system must refuse to use mock/simple_flat fallbacks.
# In production (strict) mode, set this to false so fallback is never silent.
LOCAL_RAG_ALLOW_FALLBACK: bool = os.getenv(
    "LOCAL_RAG_ALLOW_FALLBACK",
    "true",
).lower() in {"1", "true", "yes"}
