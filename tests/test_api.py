import shutil
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")

from fastapi.testclient import TestClient

import local_rag_core.interfaces.api as api
from local_rag_core.db.sqlite import db_session
from local_rag_core.packs.manager import PackManager


@pytest.fixture
def api_client(temp_db_path, temp_dir, monkeypatch):
    """Fixture that configures the API database path and returns a FastAPI TestClient."""
    monkeypatch.setattr(api, "DB_PATH", temp_db_path)
    monkeypatch.setattr(api, "API_TOKEN", "test-local-token")
    monkeypatch.setattr(api, "API_ALLOWED_ROOTS", (temp_dir.resolve(),))
    return TestClient(
        api.app,
        headers={"X-Local-RAG-Token": "test-local-token"},
    )

def test_api_health(api_client):
    """Test GET /health returns expected status and counts."""
    response = api_client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "OK"
    assert data["registered_packs"] == 0
    assert data["indexed_chunks"] == 0

def test_api_list_packs_empty(api_client):
    """Test GET /packs returns empty list initially."""
    response = api_client.get("/packs")
    assert response.status_code == 200
    assert response.json() == []

def test_api_list_packs_after_ingestion(api_client, temp_dir, temp_db_path):
    """Test GET /packs returns the ingested packs."""
    # Ingest document
    doc_path = temp_dir / "api_doc.txt"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("FastAPI test content.")
        
    manager = PackManager(temp_db_path)
    manager.ingest_path(doc_path, pack_id="api_pack", source_type="pack")
    
    response = api_client.get("/packs")
    assert response.status_code == 200
    packs = response.json()
    assert len(packs) == 1
    assert packs[0]["pack_id"] == "api_pack"
    assert packs[0]["status"] == "enabled"

def test_api_search_and_chunk(api_client, temp_dir, temp_db_path):
    """Test POST /search and GET /chunks/{chunk_id}."""
    # Ingest document
    doc_path = temp_dir / "api_search.md"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("# API Guide\n\nThis is a specific entry for testing HTTP search.")
        
    manager = PackManager(temp_db_path)
    manager.ingest_path(doc_path, pack_id="api_guide", source_type="private")
    
    # 1. Search for keyword
    query_payload = {
        "query": "HTTP search",
        "limit": 5,
        "mode": "hybrid",
        "scope_private": True,
        "rerank": "none"
    }
    response = api_client.post("/search", json=query_payload)
    assert response.status_code == 200
    results = response.json()
    assert len(results) >= 1
    chunk_id = results[0]["chunk_id"]
    assert "api_guide" in chunk_id
    
    # 2. Get Chunk Details
    res_chunk = api_client.get(f"/chunks/{chunk_id}")
    assert res_chunk.status_code == 200
    chunk = res_chunk.json()
    assert chunk["chunk_id"] == chunk_id
    assert "HTTP search" in chunk["text"]
    
    # 3. Test non-existent chunk
    res_missing_chunk = api_client.get("/chunks/nonexistent_chunk")
    assert res_missing_chunk.status_code == 404

def test_api_enable_disable_pack(api_client, temp_dir, temp_db_path):
    """Test POST /packs/{pack_id}/disable and /enable endpoints."""
    # Ingest document under a pack
    doc_path = temp_dir / "doc_b.txt"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("Searchable API text.")
        
    manager = PackManager(temp_db_path)
    manager.ingest_path(doc_path, pack_id="pack_b", source_type="pack")
    
    # 1. Disable pack
    res_disable = api_client.post("/packs/pack_b/disable")
    assert res_disable.status_code == 200
    assert res_disable.json()["status"] == "disabled"
    
    # 2. Confirm disabled status in search (should have no results)
    query_payload = {
        "query": "Searchable API text",
        "scope_private": False,
        "scope_packs": ["pack_b"]
    }
    res_search = api_client.post("/search", json=query_payload)
    assert res_search.status_code == 200
    assert res_search.json() == []
    
    # 3. Enable pack
    res_enable = api_client.post("/packs/pack_b/enable")
    assert res_enable.status_code == 200
    assert res_enable.json()["status"] == "enabled"
    
    # 4. Search should succeed now
    res_search_enabled = api_client.post("/search", json=query_payload)
    assert res_search_enabled.status_code == 200
    assert len(res_search_enabled.json()) >= 1
    
    # 5. Enable non-existent pack should return 404
    res_missing = api_client.post("/packs/nonexistent_pack/enable")
    assert res_missing.status_code == 404

def test_api_project_ingest(api_client, temp_dir):
    """Test POST /project/ingest endpoint."""
    # 1. Create a dummy code file in project directory
    proj_dir = temp_dir / "my_project"
    proj_dir.mkdir()
    code_path = proj_dir / "main.py"
    with open(code_path, "w", encoding="utf-8") as f:
        f.write("def hello_world():\n    print('Hello from project RAG!')")
        
    # 2. Ingest project
    payload = {
        "path": str(proj_dir),
        "project": "test_proj"
    }
    response = api_client.post("/project/ingest", json=payload)
    assert response.status_code == 201
    res_data = response.json()
    assert res_data["status"] == "success"
    assert res_data["project"] == "test_proj"
    assert res_data["chunks_inserted"] >= 1
    
    # 3. Perform a search to verify it finds def hello_world
    search_payload = {
        "query": "Hello from project RAG",
        "scope_private": True,
        "mode": "hybrid"
    }
    search_res = api_client.post("/search", json=search_payload)
    assert search_res.status_code == 200
    results = search_res.json()
    assert len(results) >= 1
    assert "test_proj" in results[0]["chunk_id"]
    assert results[0]["source_type"] == "private_project"

def test_api_pack_build_export_import(api_client, temp_dir, temp_db_path):
    # 1. Build Pack API
    src_dir = temp_dir / "src_api_build"
    src_dir.mkdir()
    with open(src_dir / "api_doc.txt", "w", encoding="utf-8") as f:
        f.write("FastAPI API build document test.")
        
    payload_build = {
        "pack_id": "api_built_pack",
        "source_dir": str(src_dir),
        "name": "API Built Pack",
        "domain": "api_test"
    }
    res_build = api_client.post("/packs/build", json=payload_build)
    assert res_build.status_code == 200
    assert "api_built_pack" in res_build.json()["path"]
    
    # 2. Export Pack API
    archive_path = temp_dir / "api_built_pack.tar.gz"
    payload_export = {
        "pack_id": "api_built_pack",
        "output_path": str(archive_path)
    }
    res_export = api_client.post("/packs/export", json=payload_export)
    assert res_export.status_code == 200
    assert "api_built_pack.tar.gz" in res_export.json()["archive_path"]
    
    # Remove from database and folders to prepare for import
    manager = PackManager(temp_db_path)
    shutil.rmtree(Path(manager.registry.get_pack("api_built_pack").path))
    with db_session(temp_db_path) as conn:
        conn.execute("DELETE FROM chunks WHERE pack_id = 'api_built_pack'")
        conn.execute("DELETE FROM packs WHERE pack_id = 'api_built_pack'")
        
    # 3. Import Pack API
    payload_import = {
        "archive_path": str(archive_path)
    }
    res_import = api_client.post("/packs/import", json=payload_import)
    assert res_import.status_code == 200
    assert "api_built_pack" in res_import.json()["path"]


def test_api_write_endpoints_require_token(api_client, temp_dir):
    response = api_client.post(
        "/project/ingest",
        json={"path": str(temp_dir), "project": "token_test"},
        headers={"X-Local-RAG-Token": "wrong-token"},
    )

    assert response.status_code == 401


def test_api_rejects_paths_outside_allowed_roots(
    api_client, temp_dir, monkeypatch
):
    allowed_root = temp_dir / "allowed"
    allowed_root.mkdir()
    monkeypatch.setattr(api, "API_ALLOWED_ROOTS", (allowed_root.resolve(),))

    response = api_client.post(
        "/project/ingest",
        json={"path": str(temp_dir), "project": "outside_root"},
    )

    assert response.status_code == 403
    assert "allowed roots" in response.json()["detail"]


def test_api_rejects_invalid_project_id_as_client_error(
    api_client, temp_dir
):
    response = api_client.post(
        "/project/ingest",
        json={"path": str(temp_dir), "project": "../outside"},
    )

    assert response.status_code == 400
    assert "pack_id" in response.json()["detail"]

# HARD.3 auth tests added below

def test_api_write_endpoints_reject_no_auth(temp_db_path, temp_dir, monkeypatch):
    monkeypatch.setattr(api, "DB_PATH", temp_db_path)
    monkeypatch.setattr(api, "API_TOKEN", "sk-test-123")
    monkeypatch.setattr(api, "API_ALLOWED_ROOTS", (temp_dir.resolve(),))
    from fastapi.testclient import TestClient
    c = TestClient(api.app)
    paths = ["/packs/x/enable", "/packs/x/disable"]
    for p in paths:
        r = c.post(p)
        assert r.status_code in (401, 403, 503)


def test_api_wrong_credential_rejected(temp_db_path, temp_dir, monkeypatch):
    monkeypatch.setattr(api, "DB_PATH", temp_db_path)
    monkeypatch.setattr(api, "API_TOKEN", "correct-one")
    monkeypatch.setattr(api, "API_ALLOWED_ROOTS", (temp_dir.resolve(),))
    from fastapi.testclient import TestClient
    c = TestClient(api.app, headers={"X-Local-RAG-Token": "wrong-one"})
    for path in ["/packs/x/enable", "/packs/x/disable"]:
        r = c.post(path)
        assert r.status_code in (401, 403, 503)
    r = c.post("/packs/build", json={"pack_id": "x", "source_dir": str(temp_dir), "name": "X"})
    assert r.status_code in (401, 403, 503)
    r = c.post("/project/ingest", json={"path": str(temp_dir), "project": "p"})
    assert r.status_code in (401, 403, 503)


def test_api_unauthorized_no_side_effects(temp_db_path, temp_dir, monkeypatch):
    monkeypatch.setattr(api, "DB_PATH", temp_db_path)
    monkeypatch.setattr(api, "API_TOKEN", "real-one")
    monkeypatch.setattr(api, "API_ALLOWED_ROOTS", (temp_dir.resolve(),))
    from fastapi.testclient import TestClient

    from local_rag_core.db.sqlite import db_session
    c = TestClient(api.app)
    with db_session(temp_db_path) as conn:
        pb = conn.execute("SELECT count(*) FROM packs").fetchone()[0]
        cb = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    src = temp_dir / "nofx"
    src.mkdir()
    (src / "d.txt").write_text("test", encoding="utf-8")
    c.post("/packs/build", json={"pack_id": "nofx", "source_dir": str(src), "name": "N"})
    c.post("/project/ingest", json={"path": str(src), "project": "nofx_p"})
    with db_session(temp_db_path) as conn:
        pa = conn.execute("SELECT count(*) FROM packs").fetchone()[0]
        ca = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    assert pa == pb
    assert ca == cb


def test_api_no_credential_configured_is_safe(temp_db_path, temp_dir, monkeypatch):
    monkeypatch.setattr(api, "DB_PATH", temp_db_path)
    monkeypatch.setattr(api, "API_TOKEN", None)
    monkeypatch.setattr(api, "API_ALLOWED_ROOTS", (temp_dir.resolve(),))
    from fastapi.testclient import TestClient
    c = TestClient(api.app)
    r = c.post("/project/ingest", json={"path": str(temp_dir), "project": "s"}, headers={"X-Local-RAG-Token": "any"})
    assert r.status_code == 503
