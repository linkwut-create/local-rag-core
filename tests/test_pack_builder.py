import io
import tarfile

import pytest

from local_rag_core.db.sqlite import db_session
from local_rag_core.packs.manager import PackManager
from local_rag_core.schemas import Chunk


def test_build_pack(temp_db_path, temp_dir):
    # Setup source dir
    src_dir = temp_dir / "src_docs"
    src_dir.mkdir()
    with open(src_dir / "intro.md", "w", encoding="utf-8") as f:
        f.write("# Introduction\n\nThis is fastapi documentation builder test.")

    manager = PackManager(temp_db_path)
    # Monkeypatch configuration paths to use temp directories
    pack_dir = temp_dir / "packs"
    pack_dir.mkdir()
    manager.packs_dir = pack_dir
    
    pack_path = manager.build_pack(
        pack_id="fastapi_docs_test",
        source_dir=src_dir,
        name="FastAPI Test Pack",
        domain="web",
        description="FastAPI documentation build test description"
    )
    
    # Assert directory structure
    assert pack_path.exists()
    assert (pack_path / "manifest.json").exists()
    assert (pack_path / "chunks.sqlite").exists()
    assert (pack_path / "index.zvec").exists()
    assert (pack_path / "sources" / "intro.md").exists()

def test_export_pack(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    # Mock pack directory
    pack_dir = temp_dir / "packs"
    pack_dir.mkdir()
    manager.packs_dir = pack_dir
    
    # Create fake pack
    p_id = "test_export"
    (pack_dir / p_id).mkdir()
    with open(pack_dir / p_id / "manifest.json", "w") as f:
        f.write('{"pack_id": "test_export", "name": "Export Pack", "source_type": "pack", "status": "enabled"}')
        
    export_dir = temp_dir / "exports"
    export_dir.mkdir()
    archive_path = manager.export_pack(p_id, output_path=export_dir / "test_export.tar.gz")
    
    assert archive_path.exists()
    assert archive_path.name == "test_export.tar.gz"

def test_import_pack(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    pack_dir = temp_dir / "packs"
    pack_dir.mkdir()
    manager.packs_dir = pack_dir
    
    # Create a source pack to archive first
    p_id = "test_import"
    src_pack_path = pack_dir / p_id
    src_pack_path.mkdir()
    with open(src_pack_path / "manifest.json", "w") as f:
        f.write('{"pack_id": "test_import", "name": "Import Test", "source_type": "pack", "status": "enabled"}')
    # Create local SQLite db in source pack
    from local_rag_core.db.fts import store_chunks
    from local_rag_core.db.sqlite import init_db
    from local_rag_core.packs.registry import PackRegistry
    pack_db = src_pack_path / "chunks.sqlite"
    init_db(pack_db)
    
    # Register pack in local DB first to satisfy foreign key constraint
    local_reg = PackRegistry(pack_db)
    local_reg.register_pack(src_pack_path / "manifest.json")
    
    chunk = Chunk(
        chunk_id="test_import:chunk1",
        pack_id="test_import",
        source_type="pack",
        text="Imported chunk contents",
        created_at="2026-06-14T20:00:00"
    )
    store_chunks(pack_db, [chunk])
    
    # Export it
    archive_path = manager.export_pack(p_id, output_path=temp_dir / "test_import.tar.gz")
    
    # Delete source pack dir to simulate clean import
    import shutil
    shutil.rmtree(src_pack_path)
    
    # Import
    imported_path = manager.import_pack(archive_path)
    assert imported_path.exists()
    assert (imported_path / "manifest.json").exists()
    
    # Assert it was registered in global DB
    pack = manager.registry.get_pack("test_import")
    assert pack is not None
    
    # Assert chunk was merged
    with db_session(temp_db_path) as conn:
        row = conn.execute("SELECT * FROM chunks WHERE chunk_id = 'test_import:chunk1'").fetchone()
    assert row is not None
    assert row["text"] == "Imported chunk contents"


@pytest.mark.parametrize(
    "pack_id",
    [
        "../escape",
        "..\\escape",
        "/absolute",
        "a/b",
        "CON",
        "NUL.txt",
        "name.",
    ],
)
def test_pack_operations_reject_unsafe_pack_ids(temp_db_path, temp_dir, pack_id):
    manager = PackManager(temp_db_path)
    manager.packs_dir = temp_dir / "packs"
    source_dir = temp_dir / "source"
    source_dir.mkdir()
    (source_dir / "doc.txt").write_text("safe documentation", encoding="utf-8")

    with pytest.raises(ValueError, match="pack_id"):
        manager.build_pack(pack_id=pack_id, source_dir=source_dir, name="Unsafe")


def test_build_pack_excludes_sensitive_files(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    manager.packs_dir = temp_dir / "packs"
    source_dir = temp_dir / "source"
    source_dir.mkdir()
    (source_dir / "doc.md").write_text("# Safe\n\nPublic content.", encoding="utf-8")
    (source_dir / ".env").write_text("TOKEN=secret", encoding="utf-8")
    (source_dir / "private.pem").write_text("secret key", encoding="utf-8")

    pack_path = manager.build_pack("safe_pack", source_dir, "Safe Pack")

    assert (pack_path / "sources" / "doc.md").exists()
    assert not (pack_path / "sources" / ".env").exists()
    assert not (pack_path / "sources" / "private.pem").exists()


def test_rebuild_pack_removes_stale_sources_and_chunks(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    manager.packs_dir = temp_dir / "packs"
    source_dir = temp_dir / "source"
    source_dir.mkdir()
    stale_file = source_dir / "stale.txt"
    stale_file.write_text("stale pack marker", encoding="utf-8")

    pack_path = manager.build_pack("rebuilt_pack", source_dir, "Rebuilt")
    stale_file.unlink()
    (source_dir / "current.txt").write_text(
        "current pack marker",
        encoding="utf-8",
    )

    manager.build_pack("rebuilt_pack", source_dir, "Rebuilt")

    assert not (pack_path / "sources" / "stale.txt").exists()
    assert (pack_path / "sources" / "current.txt").exists()
    with db_session(temp_db_path) as conn:
        texts = {
            row["text"]
            for row in conn.execute(
                "SELECT text FROM chunks WHERE pack_id = ?",
                ("rebuilt_pack",),
            ).fetchall()
        }
    assert texts == {"current pack marker"}


def test_build_pack_does_not_scan_its_managed_output_directory(
    temp_db_path, temp_dir
):
    source_dir = temp_dir / "source_root"
    source_dir.mkdir()
    (source_dir / "doc.txt").write_text("root documentation", encoding="utf-8")
    manager = PackManager(temp_db_path)
    manager.packs_dir = source_dir / "packs"

    pack_path = manager.build_pack(
        "non_recursive_pack",
        source_dir,
        "Non Recursive",
    )

    assert (pack_path / "sources" / "doc.txt").exists()
    assert not (pack_path / "sources" / "packs").exists()


def test_import_pack_rejects_path_traversal(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    manager.packs_dir = temp_dir / "packs"
    archive_path = temp_dir / "malicious.tar.gz"

    with tarfile.open(archive_path, "w:gz") as archive:
        manifest = (
            b'{"pack_id":"safe_pack","name":"Safe","source_type":"pack",'
            b'"status":"enabled"}'
        )
        manifest_info = tarfile.TarInfo("manifest.json")
        manifest_info.size = len(manifest)
        archive.addfile(manifest_info, io.BytesIO(manifest))

        payload = b"escaped"
        traversal_info = tarfile.TarInfo("../escaped.txt")
        traversal_info.size = len(payload)
        archive.addfile(traversal_info, io.BytesIO(payload))

    with pytest.raises(ValueError, match="unsafe archive member"):
        manager.import_pack(archive_path)

    assert not (temp_dir / "escaped.txt").exists()


def test_invalid_import_does_not_replace_existing_pack(
    temp_db_path, temp_dir
):
    manager = PackManager(temp_db_path)
    manager.packs_dir = temp_dir / "packs"
    existing_pack = manager.packs_dir / "stable_pack"
    existing_pack.mkdir(parents=True)
    marker = existing_pack / "keep.txt"
    marker.write_text("keep existing data", encoding="utf-8")
    archive_path = temp_dir / "invalid.tar.gz"

    with tarfile.open(archive_path, "w:gz") as archive:
        manifest = (
            b'{"pack_id":"stable_pack","name":"Replacement",'
            b'"source_type":"pack","status":"enabled"}'
        )
        manifest_info = tarfile.TarInfo("manifest.json")
        manifest_info.size = len(manifest)
        archive.addfile(manifest_info, io.BytesIO(manifest))

    with pytest.raises(ValueError, match=r"chunks\.sqlite"):
        manager.import_pack(archive_path)

    assert marker.read_text(encoding="utf-8") == "keep existing data"
