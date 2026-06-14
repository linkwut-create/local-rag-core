from pathlib import Path

from local_rag_core.security.permissions import should_ignore


def test_should_ignore_rules():
    # 1. Test ignored files and folders
    assert should_ignore(Path("src/.git/config")) is True
    assert should_ignore(Path("src/node_modules/lodash/index.js")) is True
    assert should_ignore(Path("src/__pycache__/utils.cpython-311.pyc")) is True
    assert should_ignore(Path("src/dist/main.js")) is True
    assert should_ignore(Path("src/build/index.html")) is True
    assert should_ignore(Path(".env")) is True
    assert should_ignore(Path(".env.local")) is True
    assert should_ignore(Path("secrets/key.pem")) is True
    assert should_ignore(Path("secrets/token.key")) is True
    assert should_ignore(Path("secrets/cert.p12")) is True
    assert should_ignore(Path("storage/db.sqlite")) is True
    assert should_ignore(Path("storage/registry.db")) is True
    assert should_ignore(Path("logs/app.log")) is True
    
    # 2. Test permitted files
    assert should_ignore(Path("src/main.py")) is False
    assert should_ignore(Path("docs/README.md")) is False
    assert should_ignore(Path("data/notes/notes.txt")) is False
    assert should_ignore(Path("src/config.py")) is False
