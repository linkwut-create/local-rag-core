from pathlib import Path

import pytest
from typer.testing import CliRunner

import local_rag_core.interfaces.cli as cli
from local_rag_core.db.sqlite import db_session


@pytest.fixture
def cli_db(temp_db_path, monkeypatch):
    """Fixture that configures the CLI database path to use the temp test database."""
    monkeypatch.setattr(cli, "DB_PATH", temp_db_path)
    return temp_db_path

def test_cli_health(cli_db):
    runner = CliRunner()
    result = runner.invoke(cli.app, ["health"])
    assert result.exit_code == 0
    assert "Database: OK" in result.stdout
    assert "FTS5: OK" in result.stdout
    assert ("Embedding backend: mock" in result.stdout or
            "Embedding backend: bge-m3" in result.stdout)
    assert "Vector backend:" in result.stdout
    assert ("Reranker backend: mock" in result.stdout or
            "Reranker backend: bge-reranker" in result.stdout)
    assert "Registered packs: 0" in result.stdout

def test_cli_pack_list_empty(cli_db):
    runner = CliRunner()
    result = runner.invoke(cli.app, ["pack", "list"])
    assert result.exit_code == 0
    assert "No packs registered yet." in result.stdout

def test_cli_ingest_and_search(cli_db, temp_dir):
    runner = CliRunner()
    
    # 1. Create a document
    doc_path = temp_dir / "cli_test.md"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("# CLI Heading\n\nThis is a CLI test entry for local-rag-core search.")
        
    # 2. Ingest
    result_ingest = runner.invoke(cli.app, [
        "ingest", str(doc_path), "--pack", "cli_pack", "--source-type", "pack"
    ])
    assert result_ingest.exit_code == 0
    assert "Successfully ingested path" in result_ingest.stdout
    
    # 3. List packs
    result_list = runner.invoke(cli.app, ["pack", "list"])
    assert result_list.exit_code == 0
    assert "cli_pack" in result_list.stdout
    
    # 4. Search
    result_search = runner.invoke(cli.app, ["search", "local-rag-core"])
    assert result_search.exit_code == 0
    assert "Found 1 matches" in result_search.stdout
    assert "cli_pack" in result_search.stdout
    
    # 5. Extract chunk ID from search output to query details
    # Sample line: [1] Chunk ID: cli_pack:checksum (Score: ...)
    import re
    chunk_match = re.search(r'Chunk ID:\s+(cli_pack:[a-f0-9]+)', result_search.stdout)
    assert chunk_match is not None
    chunk_id = chunk_match.group(1)
    
    # 6. Retrieve chunk details
    result_chunk = runner.invoke(cli.app, ["chunk", "get", chunk_id])
    assert result_chunk.exit_code == 0
    assert f"Chunk ID: {chunk_id}" in result_chunk.stdout
    assert "This is a CLI test entry for local-rag-core search." in result_chunk.stdout

def test_cli_enable_disable_pack(cli_db, temp_dir):
    runner = CliRunner()
    
    # 1. Ingest a document under pack_a
    doc_path = temp_dir / "doc_a.txt"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("Some searchable query content.")
        
    runner.invoke(cli.app, ["ingest", str(doc_path), "--pack", "pack_a", "--source-type", "private"])
    
    # 2. Search should work
    res_search = runner.invoke(cli.app, ["search", "searchable query"])
    assert "Found 1 matches" in res_search.stdout
    
    # 3. Disable pack
    res_disable = runner.invoke(cli.app, ["pack", "disable", "pack_a"])
    assert res_disable.exit_code == 0
    assert "Pack 'pack_a' is now disabled" in res_disable.stdout
    
    # 4. Search should not return anything
    res_search_disabled = runner.invoke(cli.app, ["search", "searchable query"])
    assert "No results found" in res_search_disabled.stdout
    
    # 5. Enable pack
    res_enable = runner.invoke(cli.app, ["pack", "enable", "pack_a"])
    assert res_enable.exit_code == 0
    assert "Pack 'pack_a' is now enabled" in res_enable.stdout
    
    # 6. Search should work again
    res_search_enabled = runner.invoke(cli.app, ["search", "searchable query"])
    assert "Found 1 matches" in res_search_enabled.stdout

def test_cli_project_ingest(cli_db, temp_dir):
    runner = CliRunner()
    
    # 1. Create a project directory with a python file
    proj_dir = temp_dir / "my_project"
    proj_dir.mkdir()
    code_path = proj_dir / "app.py"
    with open(code_path, "w", encoding="utf-8") as f:
        f.write("def my_func():\n    return 'cli project ingest test'")
        
    # 2. Ingest
    result_ingest = runner.invoke(cli.app, [
        "project", "ingest", str(proj_dir), "--project", "cli_proj"
    ])
    assert result_ingest.exit_code == 0
    assert "Successfully ingested project path" in result_ingest.stdout
    assert "Project Chunks inserted/indexed" in result_ingest.stdout
    
    # 3. Search
    result_search = runner.invoke(cli.app, ["search", "cli project ingest test"])
    assert result_search.exit_code == 0
    assert "Found 1 matches" in result_search.stdout
    assert "cli_proj" in result_search.stdout
    assert "Source Type: private_project" in result_search.stdout

def test_cli_standalone_rag_project(cli_db, temp_dir, capsys, monkeypatch):
    # Setup args
    proj_dir = temp_dir / "go_project"
    proj_dir.mkdir()
    code_path = proj_dir / "main.go"
    with open(code_path, "w", encoding="utf-8") as f:
        f.write("package main\n\nfunc main() {\n    println(\"standalone CLI test\")\n}")
        
    monkeypatch.setattr("sys.argv", ["rag-project", str(proj_dir), "--project", "standalone_proj"])
    
    # Execute standalone entrypoint
    with pytest.raises(SystemExit) as excinfo:
        cli.run_rag_project()
        
    assert excinfo.value.code == 0
    captured = capsys.readouterr()
    assert "Successfully ingested project path" in captured.out
    
    # Verify search
    runner = CliRunner()
    result_search = runner.invoke(cli.app, ["search", "standalone CLI test"])
    assert result_search.exit_code == 0
    assert "standalone_proj" in result_search.stdout

def test_cli_pack_build_export_import(cli_db, temp_dir, monkeypatch):
    from typer.testing import CliRunner
    runner = CliRunner()
    monkeypatch.setattr(cli, "DB_PATH", cli_db)
    
    # 1. Build pack
    src_dir = temp_dir / "src_build"
    src_dir.mkdir()
    with open(src_dir / "doc.txt", "w", encoding="utf-8") as f:
        f.write("FastAPI CLI build document test.")
        
    result_build = runner.invoke(cli.app, [
        "pack", "build", "cli_built_pack", str(src_dir), 
        "--name", "CLI Built Pack", "--domain", "test"
    ])
    assert result_build.exit_code == 0
    assert "Successfully built pack" in result_build.stdout
    
    # 2. Export pack
    archive_path = temp_dir / "cli_built_pack.tar.gz"
    result_export = runner.invoke(cli.app, [
        "pack", "export", "cli_built_pack", "--output", str(archive_path)
    ])
    assert result_export.exit_code == 0
    assert "Successfully exported pack" in result_export.stdout
    
    # 3. Disable and delete pack to verify import
    runner.invoke(cli.app, ["pack", "disable", "cli_built_pack"])
    # Delete from database and file system
    import shutil

    from local_rag_core.packs.manager import PackManager
    manager = PackManager(cli_db)
    shutil.rmtree(Path(manager.registry.get_pack("cli_built_pack").path))
    with db_session(cli_db) as conn:
        conn.execute("DELETE FROM chunks WHERE pack_id = 'cli_built_pack'")
        conn.execute("DELETE FROM packs WHERE pack_id = 'cli_built_pack'")
        
    # 4. Import pack
    result_import = runner.invoke(cli.app, [
        "pack", "import", str(archive_path)
    ])
    assert result_import.exit_code == 0
    assert "Successfully imported pack" in result_import.stdout
