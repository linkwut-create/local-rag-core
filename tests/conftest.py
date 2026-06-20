import sys

# Mock tiktoken to prevent network downloads of vocab files during tests
sys.modules['tiktoken'] = None

import os
import shutil
import tempfile
from pathlib import Path

import pytest

from local_rag_core.db.sqlite import init_db


@pytest.fixture
def temp_db_path() -> Path:
    """Fixture that yields a path to a temporary SQLite database with schemas migrated."""
    fd, path_str = tempfile.mkstemp(suffix=".sqlite")
    os.close(fd)
    db_path = Path(path_str)
    
    # Run migrations to initialize the schema
    init_db(db_path)
    
    yield db_path
    
    # Cleanup temp database file
    if db_path.exists():
        try:
            db_path.unlink()
        except OSError:
            pass

@pytest.fixture
def temp_dir() -> Path:
    """Fixture that yields a path to a temporary directory."""
    temp_dir_path = tempfile.mkdtemp()
    yield Path(temp_dir_path)
    shutil.rmtree(temp_dir_path, ignore_errors=True)


@pytest.fixture(autouse=True)
def default_to_mock_embedding_backend(monkeypatch, request) -> None:
    """Keep ordinary tests on the fast deterministic embedding backend."""
    if request.node.get_closest_marker("real_model"):
        return

    import local_rag_core.config

    monkeypatch.setattr(
        local_rag_core.config,
        "LOCAL_RAG_EMBEDDING_BACKEND",
        "mock",
    )
