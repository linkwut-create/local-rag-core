import json

import pytest

from local_rag_core.db.fts import search_keyword, store_chunks
from local_rag_core.db.sqlite import db_session
from local_rag_core.ingest.markdown_loader import MarkdownLoader
from local_rag_core.ingest.text_loader import TextLoader
from local_rag_core.packs.manager import PackManager
from local_rag_core.schemas import Chunk
from local_rag_core.vector.zvec_store import SimpleFlatVectorStore


def test_markdown_loader(temp_dir):
    md_content = """# Main Header

This is content under H1.

## Sub Header

This is content under H2.
"""
    file_path = temp_dir / "doc.md"
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(md_content)
        
    loader = MarkdownLoader()
    docs = loader.load(file_path)
    
    assert len(docs) == 2
    
    assert docs[0].metadata["title"] == "Main Header"
    assert docs[0].metadata["section"] == "Main Header"
    assert docs[0].text == "This is content under H1."
    
    assert docs[1].metadata["title"] == "Sub Header"
    assert docs[1].metadata["section"] == "Main Header > Sub Header"
    assert docs[1].text == "This is content under H2."

def test_text_loader(temp_dir):
    text_content = "Just plain text content."
    file_path = temp_dir / "doc.txt"
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(text_content)
        
    loader = TextLoader()
    docs = loader.load(file_path)
    
    assert len(docs) == 1
    assert docs[0].text == text_content
    assert docs[0].metadata["title"] == "doc.txt"

def test_ingest_and_keyword_search(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    
    # 1. Create source file
    md_content = """# FastAPI Guide

FastAPI is a modern web framework for Python.
It handles background tasks efficiently.
"""
    file_path = temp_dir / "fastapi.md"
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(md_content)
        
    # 2. Ingest
    chunks_inserted = manager.ingest_path(
        target_path=file_path,
        pack_id="fastapi_pack",
        source_type="pack"
    )
    
    assert chunks_inserted > 0
    
    # 3. Test Keyword Search
    results = search_keyword(
        db_path=temp_db_path,
        query="background tasks",
        scope_private=True
    )
    
    assert len(results) == 1
    assert results[0].pack_id == "fastapi_pack"
    assert results[0].source_type == "pack"
    assert "background tasks" in results[0].text.lower()
    
    # 4. Test Deduplication: ingesting same file again should insert 0 chunks
    re_inserted = manager.ingest_path(
        target_path=file_path,
        pack_id="fastapi_pack",
        source_type="pack"
    )
    assert re_inserted == 0

def test_disabled_pack_not_searched(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    
    md_content = """# Philosophy Notes

Action is the intuitive self-expression.
"""
    file_path = temp_dir / "philosophy.md"
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(md_content)
        
    manager.ingest_path(
        target_path=file_path,
        pack_id="philosophy_pack",
        source_type="pack"
    )
    
    # Verify searchable when enabled
    results = search_keyword(temp_db_path, "intuitive self-expression")
    assert len(results) == 1
    
    # Disable pack
    manager.registry.disable_pack("philosophy_pack")
    
    # Verify not searchable
    results_disabled = search_keyword(temp_db_path, "intuitive self-expression")
    assert len(results_disabled) == 0


def test_project_ingest_does_not_write_manifest_to_source_project(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    
    # Create source file in directory
    src_dir = temp_dir / "my_project"
    src_dir.mkdir()
    doc_file = src_dir / "main.py"
    with open(doc_file, "w", encoding="utf-8") as f:
        f.write("def hello():\n    print('Hello World')\n")
        
    # Ingest project
    chunks_inserted = manager.ingest_path(
        target_path=src_dir,
        pack_id="my_project_pack",
        source_type="private_project"
    )
    
    assert chunks_inserted > 0
    
    # Verify no manifest_*.json is in the source directory
    manifests_in_src = list(src_dir.glob("manifest_*.json"))
    assert len(manifests_in_src) == 0
    assert not (src_dir / "manifest.json").exists()
    
    # Verify manifest.json exists in temp private_kb path instead
    expected_manifest = manager.private_kb_dir / "my_project_pack" / "manifest.json"
    assert expected_manifest.exists()


def test_ingest_rejects_source_type_change(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    path = temp_dir / "identity.txt"
    path.write_text("private identity", encoding="utf-8")
    manager.ingest_path(path, "identity_pack", "private")

    with pytest.raises(ValueError, match="already registered"):
        manager.ingest_path(path, "identity_pack", "pack")


def test_identical_text_in_different_files_keeps_both_sources(
    temp_db_path, temp_dir
):
    manager = PackManager(temp_db_path)
    source_dir = temp_dir / "duplicate_sources"
    source_dir.mkdir()
    text = "The same reusable documentation paragraph."
    (source_dir / "first.txt").write_text(text, encoding="utf-8")
    (source_dir / "second.txt").write_text(text, encoding="utf-8")

    assert manager.ingest_path(source_dir, "duplicate_pack", "pack") == 2

    with db_session(temp_db_path) as conn:
        rows = conn.execute(
            "SELECT chunk_id, source_path FROM chunks WHERE pack_id = ?",
            ("duplicate_pack",),
        ).fetchall()

    assert len(rows) == 2
    assert len({row["chunk_id"] for row in rows}) == 2
    assert {row["source_path"] for row in rows} == {
        str((source_dir / "first.txt").resolve()),
        str((source_dir / "second.txt").resolve()),
    }


def test_reingest_removes_changed_and_deleted_chunks_and_vectors(
    temp_db_path, temp_dir
):
    manager = PackManager(
        temp_db_path,
        vector_store=SimpleFlatVectorStore(temp_db_path.parent / "zvec"),
    )
    source_dir = temp_dir / "changing_sources"
    source_dir.mkdir()
    changed_file = source_dir / "changed.txt"
    deleted_file = source_dir / "deleted.txt"
    changed_file.write_text("old unique marker", encoding="utf-8")
    deleted_file.write_text("deleted unique marker", encoding="utf-8")

    assert manager.ingest_path(source_dir, "changing_pack", "pack") == 2
    with db_session(temp_db_path) as conn:
        old_ids = {
            row["chunk_id"]
            for row in conn.execute(
                "SELECT chunk_id FROM chunks WHERE pack_id = ?",
                ("changing_pack",),
            ).fetchall()
        }

    changed_file.write_text("new unique marker", encoding="utf-8")
    deleted_file.unlink()

    assert manager.ingest_path(source_dir, "changing_pack", "pack") == 1
    assert search_keyword(temp_db_path, "old unique marker") == []
    assert search_keyword(temp_db_path, "deleted unique marker") == []
    assert len(search_keyword(temp_db_path, "new unique marker")) == 1

    vector_file = (
        manager.vector_store.base_dir
        / "changing_pack"
        / "index_fallback.json"
    )
    vector_data = json.loads(vector_file.read_text(encoding="utf-8"))
    assert old_ids.isdisjoint(vector_data["ids"])


def test_reingest_removes_stale_chunk_when_existing_source_path_resolves_same(
    temp_db_path, temp_dir
):
    manager = PackManager(
        temp_db_path,
        vector_store=SimpleFlatVectorStore(temp_db_path.parent / "zvec"),
    )
    source_dir = temp_dir / "source"
    source_dir.mkdir()
    doc_path = source_dir / "doc.txt"
    doc_path.write_text("current marker", encoding="utf-8")

    assert manager.ingest_path(doc_path, "path_pack", "pack") == 1
    stale_source_path = str(source_dir / "." / "doc.txt")
    store_chunks(
        temp_db_path,
        [
            Chunk(
                chunk_id="path_pack:stale_same_file",
                pack_id="path_pack",
                source_type="pack",
                text="stale marker",
                source_path=stale_source_path,
                created_at="2026-06-18T00:00:00",
            )
        ],
    )
    assert len(search_keyword(temp_db_path, "stale marker")) == 1

    assert manager.ingest_path(doc_path, "path_pack", "pack") == 0
    assert search_keyword(temp_db_path, "stale marker") == []
