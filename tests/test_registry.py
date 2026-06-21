import json
from pathlib import Path

import pytest

from local_rag_core.db.sqlite import db_session
from local_rag_core.packs.registry import PackRegistry


def create_mock_manifest(directory: Path, manifest_data: dict) -> Path:
    """Helper to create a manifest.json file in a given directory."""
    manifest_path = directory / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f)
    return manifest_path

def test_registry_initialization(temp_db_path):
    registry = PackRegistry(temp_db_path)
    packs = registry.list_packs()
    assert len(packs) == 0

def test_register_private_pack(temp_db_path, temp_dir):
    registry = PackRegistry(temp_db_path)
    
    manifest_data = {
        "pack_id": "private_notes",
        "name": "Private Notes Pack",
        "source_type": "private",
        "domain": "philosophy",
        "version": "1.0",
        "status": "enabled"
    }
    manifest_path = create_mock_manifest(temp_dir, manifest_data)
    
    pack = registry.register_pack(manifest_path)
    
    assert pack.pack_id == "private_notes"
    assert pack.name == "Private Notes Pack"
    assert pack.source_type == "private"
    assert pack.status == "enabled"
    assert Path(pack.path).resolve() == temp_dir.resolve()
    assert Path(pack.manifest_path).resolve() == manifest_path.resolve()
    
    # Verify DB entry
    packs = registry.list_packs()
    assert len(packs) == 1
    assert packs[0].pack_id == "private_notes"

def test_register_public_pack(temp_db_path, temp_dir):
    registry = PackRegistry(temp_db_path)
    
    manifest_data = {
        "pack_id": "fastapi_docs",
        "name": "FastAPI Docs Pack",
        "source_type": "pack",
        "domain": "web",
        "version": "2026-06",
        "status": "installed"
    }
    manifest_path = create_mock_manifest(temp_dir, manifest_data)
    
    pack = registry.register_pack(manifest_path)
    assert pack.source_type == "pack"
    assert pack.status == "installed"

def test_enable_disable_pack(temp_db_path, temp_dir):
    registry = PackRegistry(temp_db_path)
    
    manifest_data = {
        "pack_id": "test_pack",
        "name": "Test Pack",
        "source_type": "pack",
        "status": "installed"
    }
    manifest_path = create_mock_manifest(temp_dir, manifest_data)
    registry.register_pack(manifest_path)
    
    # Enable it
    pack = registry.enable_pack("test_pack")
    assert pack.status == "enabled"
    
    # Disable it
    pack = registry.disable_pack("test_pack")
    assert pack.status == "disabled"
    
    # Try enabling non-existent
    with pytest.raises(ValueError):
        registry.enable_pack("non_existent")

def test_audit_logging(temp_db_path, temp_dir):
    registry = PackRegistry(temp_db_path)
    
    manifest_data = {
        "pack_id": "audit_pack",
        "name": "Audit Pack",
        "source_type": "private",
        "status": "enabled"
    }
    manifest_path = create_mock_manifest(temp_dir, manifest_data)
    registry.register_pack(manifest_path)
    registry.disable_pack("audit_pack")
    
    # Check audit log in DB
    with db_session(temp_db_path) as conn:
        cursor = conn.execute("SELECT * FROM audit_log ORDER BY id ASC")
        rows = cursor.fetchall()
        
        assert len(rows) == 2
        
        assert rows[0]["action"] == "register_pack"
        assert rows[0]["target"] == "audit_pack"
        payload = json.loads(rows[0]["payload_json"])
        assert payload["name"] == "Audit Pack"
        assert payload["source_type"] == "private"
        
        assert rows[1]["action"] == "disable_pack"
        assert rows[1]["target"] == "audit_pack"
