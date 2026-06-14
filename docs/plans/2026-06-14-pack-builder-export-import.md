# Pack Builder, Export/Import, and Mounting Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build pack compilation, export/import archiving, and mounting features into `local-rag-core` to enable distributing self-contained domain documentation packages.

**Architecture:** 
1. Packs will be built from a source directory, compiling metadata and files into a self-contained pack folder containing `manifest.json`, a localized `chunks.sqlite` database, and an `index.zvec/` vector index.
2. Exporters will pack these directories into portable `.tar.gz` archives using Python's standard `shutil` library.
3. Importers will extract archives and register/merge the localized database contents and vector files into the global registry.

**Tech Stack:** Python 3.10+, SQLite, Zvec, shutil, FastAPI, Typer, pytest.

---

### Task 1: Pack Builder Core Logic in PackManager

**Files:**
- Modify: `src/local_rag_core/packs/manager.py`
- Test: `tests/test_pack_builder.py`

**Step 1: Write the failing test**
Create a new test file `tests/test_pack_builder.py` to test building a pack:

```python
import pytest
from pathlib import Path
from local_rag_core.packs.manager import PackManager
from local_rag_core.db.sqlite import db_session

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
```

**Step 2: Run test to verify it fails**
Run: `pytest tests/test_pack_builder.py::test_build_pack -v`
Expected: Fail (ImportError/AttributeError: PackManager has no attribute build_pack).

**Step 3: Write implementation in PackManager**
Implement `build_pack` inside `PackManager`:

```python
    def build_pack(
        self,
        pack_id: str,
        source_dir: Path,
        name: str,
        domain: Optional[str] = None,
        description: Optional[str] = None
    ) -> Path:
        """Compiles a documentation source directory into a self-contained pack folder."""
        import json
        from local_rag_core.packs.manifest import PackManifest
        from local_rag_core.db.sqlite import init_db
        from local_rag_core.config import PACKS_DIR
        
        # Get target pack path
        packs_dir_path = getattr(self, "packs_dir", PACKS_DIR)
        pack_path = packs_dir_path / pack_id
        pack_path.mkdir(parents=True, exist_ok=True)
        
        # Copy source files to sources/
        sources_dir = pack_path / "sources"
        sources_dir.mkdir(parents=True, exist_ok=True)
        import shutil
        for p in Path(source_dir).rglob("*"):
            if p.is_file():
                rel_path = p.relative_to(source_dir)
                dest = sources_dir / rel_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dest)
                
        # Write manifest.json
        manifest = PackManifest(
            pack_id=pack_id,
            name=name,
            source_type="pack",
            domain=domain,
            description=description,
            status="enabled"
        )
        with open(pack_path / "manifest.json", "w", encoding="utf-8") as f:
            json.dump(manifest.model_dump(), f, indent=2)
            
        # Initialize pack chunks.sqlite
        pack_db_path = pack_path / "chunks.sqlite"
        if pack_db_path.exists():
            pack_db_path.unlink()
        init_db(pack_db_path)
        
        # Ingest files into the local pack database and local vector store
        local_vector_store = ZvecStore(base_dir=pack_path / "index.zvec")
        local_manager = PackManager(db_path=pack_db_path, vector_store=local_vector_store, embedder=self.embedder)
        local_manager.ingest_path(sources_dir, pack_id=pack_id, source_type="pack")
        
        # Register in global DB and merge chunk/vector data
        self.registry.register_pack(pack_path / "manifest.json")
        self._merge_pack_data(pack_id, pack_path)
        
        return pack_path

    def _merge_pack_data(self, pack_id: str, pack_path: Path):
        """Merges chunk metadata and vectors from local pack index into the global storage."""
        from local_rag_core.db.sqlite import db_session
        from local_rag_core.db.fts import store_chunks
        pack_db_path = pack_path / "chunks.sqlite"
        
        # 1. Read chunks from pack database
        chunks_to_insert = []
        with db_session(pack_db_path) as conn:
            rows = conn.execute("SELECT * FROM chunks WHERE pack_id = ?", (pack_id,)).fetchall()
            for r in rows:
                chunks_to_insert.append(Chunk(**dict(r)))
                
        # 2. Insert into global database
        if chunks_to_insert:
            store_chunks(self.db_path, chunks_to_insert)
            
        # 3. Read vectors from pack local index and insert into global vector store
        local_vector_store = ZvecStore(base_dir=pack_path / "index.zvec")
        # Read all keys/vectors from local store
        # Since SimpleFlatVectorStore uses a simple dict, we can fetch all vectors directly
        local_index_store = local_vector_store.store
        if hasattr(local_index_store, "vectors"):
            ids = list(local_index_store.vectors.keys())
            vectors = list(local_index_store.vectors.values())
            metadata = [local_index_store.metadata.get(idx, {}) for idx in ids]
            self.vector_store.add(pack_id, ids, vectors, metadata)
```

**Step 4: Run test to verify it passes**
Run: `pytest tests/test_pack_builder.py::test_build_pack -v`
Expected: Pass.

**Step 5: Commit**
`git add src/local_rag_core/packs/manager.py tests/test_pack_builder.py`
`git commit -m "feat: implement pack builder core logic"`

---

### Task 2: Pack Exporter Core Logic

**Files:**
- Modify: `src/local_rag_core/packs/manager.py`
- Modify: `tests/test_pack_builder.py`

**Step 1: Write the failing test**
Append to `tests/test_pack_builder.py`:

```python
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
        f.write('{"pack_id": "test_export"}')
        
    export_dir = temp_dir / "exports"
    export_dir.mkdir()
    archive_path = manager.export_pack(p_id, output_path=export_dir / "test_export.tar.gz")
    
    assert archive_path.exists()
    assert archive_path.name == "test_export.tar.gz"
```

**Step 2: Run test to verify it fails**
Run: `pytest tests/test_pack_builder.py::test_export_pack -v`
Expected: Fail (PackManager has no attribute export_pack).

**Step 3: Write implementation in PackManager**
Implement `export_pack` inside `PackManager`:

```python
    def export_pack(self, pack_id: str, output_path: Optional[Path] = None) -> Path:
        """Archives an installed pack directory into a tarball archive."""
        import shutil
        from local_rag_core.config import PACKS_DIR, PROJECT_ROOT
        
        packs_dir_path = getattr(self, "packs_dir", PACKS_DIR)
        pack_path = packs_dir_path / pack_id
        if not pack_path.exists():
            raise FileNotFoundError(f"Pack '{pack_id}' is not installed at {pack_path}")
            
        if output_path is None:
            exports_dir = PROJECT_ROOT / "exports"
            exports_dir.mkdir(exist_ok=True)
            output_path = exports_dir / f"{pack_id}.tar.gz"
            
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # shutil.make_archive takes base_name (without suffix) and format
        base_name = str(output_path.parent / output_path.name.replace(".tar.gz", ""))
        archive_file = shutil.make_archive(base_name, "gztar", root_dir=pack_path)
        
        # make_archive appends extension, rename if necessary to match output_path
        if archive_file != str(output_path):
            shutil.move(archive_file, output_path)
            
        return output_path
```

**Step 4: Run test to verify it passes**
Run: `pytest tests/test_pack_builder.py::test_export_pack -v`
Expected: Pass.

**Step 5: Commit**
`git commit -am "feat: implement pack exporter core logic"`

---

### Task 3: Pack Importer Core Logic

**Files:**
- Modify: `src/local_rag_core/packs/manager.py`
- Modify: `tests/test_pack_builder.py`

**Step 1: Write the failing test**
Append to `tests/test_pack_builder.py`:

```python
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
    from local_rag_core.db.sqlite import init_db, db_session
    from local_rag_core.schemas import Chunk
    from local_rag_core.db.fts import store_chunks
    pack_db = src_pack_path / "chunks.sqlite"
    init_db(pack_db)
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
```

**Step 2: Run test to verify it fails**
Run: `pytest tests/test_pack_builder.py::test_import_pack -v`
Expected: Fail (PackManager has no attribute import_pack).

**Step 3: Write implementation in PackManager**
Implement `import_pack` inside `PackManager`:

```python
    def import_pack(self, archive_path: Path) -> Path:
        """Extracts a pack archive, registers it globally, and merges chunk/vector data."""
        import shutil
        import json
        from local_rag_core.config import PACKS_DIR
        
        archive_path = Path(archive_path)
        if not archive_path.exists():
            raise FileNotFoundError(f"Archive not found: {archive_path}")
            
        # Decompress to a temp dir first to read manifest
        import tempfile
        temp_dir = Path(tempfile.mkdtemp())
        try:
            shutil.unpack_archive(str(archive_path), extract_dir=temp_dir, format="gztar")
            
            manifest_file = temp_dir / "manifest.json"
            if not manifest_file.exists():
                raise FileNotFoundError("Archive contains no manifest.json file.")
                
            with open(manifest_file, "r", encoding="utf-8") as f:
                manifest_data = json.load(f)
                pack_id = manifest_data["pack_id"]
                
            # Copy to packs_dir
            packs_dir_path = getattr(self, "packs_dir", PACKS_DIR)
            pack_path = packs_dir_path / pack_id
            if pack_path.exists():
                shutil.rmtree(pack_path)
            shutil.copytree(temp_dir, pack_path)
            
            # Register in global registry
            self.registry.register_pack(pack_path / "manifest.json")
            # Merge chunks and vectors
            self._merge_pack_data(pack_id, pack_path)
            
            return pack_path
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
```

**Step 4: Run test to verify it passes**
Run: `pytest tests/test_pack_builder.py -v`
Expected: All 3 tests pass.

**Step 5: Commit**
`git commit -am "feat: implement pack importer core logic"`

---

### Task 4: CLI Interface Integration

**Files:**
- Modify: `src/local_rag_core/interfaces/cli.py`
- Modify: `tests/test_cli.py`

**Step 1: Write the failing test**
Append to `tests/test_cli.py`:

```python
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
```

**Step 2: Run test to verify it fails**
Run: `pytest tests/test_cli.py::test_cli_pack_build_export_import -v`
Expected: Fail (Typer Command error: "No such command").

**Step 3: Write implementation in cli.py**
Implement `build`, `export`, and `import` command methods inside `pack_app` subgroup of `src/local_rag_core/interfaces/cli.py`:

```python
@pack_app.command("build")
def pack_build(
    pack_id: str,
    source_dir: str,
    name: str = typer.Option(..., "--name", "-n", help="Name of the pack"),
    domain: Optional[str] = typer.Option(None, "--domain", "-d", help="Domain of the pack"),
    description: Optional[str] = typer.Option(None, "--desc", help="Description of the pack")
):
    """Compiles a documentation source directory into a self-contained pack."""
    target_dir = Path(source_dir)
    if not target_dir.exists():
        typer.echo(f"Error: Source directory does not exist: {source_dir}", err=True)
        raise typer.Exit(code=1)
        
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        pack_path = manager.build_pack(
            pack_id=pack_id,
            source_dir=target_dir,
            name=name,
            domain=domain,
            description=description
        )
        typer.echo(f"Successfully built pack at: {pack_path}")
    except Exception as e:
        typer.echo(f"Build error: {e}", err=True)
        raise typer.Exit(code=1)

@pack_app.command("export")
def pack_export(
    pack_id: str,
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Path to export output (.tar.gz)")
):
    """Bundles an installed pack directory into a tarball archive."""
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        output_path = Path(output) if output else None
        archive_path = manager.export_pack(pack_id, output_path=output_path)
        typer.echo(f"Successfully exported pack '{pack_id}' to: {archive_path}")
    except Exception as e:
        typer.echo(f"Export error: {e}", err=True)
        raise typer.Exit(code=1)

@pack_app.command("import")
def pack_import(
    archive: str
):
    """Decompresses and registers a pack archive into the local library."""
    archive_path = Path(archive)
    if not archive_path.exists():
        typer.echo(f"Error: Archive file does not exist: {archive}", err=True)
        raise typer.Exit(code=1)
        
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        pack_path = manager.import_pack(archive_path)
        typer.echo(f"Successfully imported pack at: {pack_path}")
    except Exception as e:
        typer.echo(f"Import error: {e}", err=True)
        raise typer.Exit(code=1)
```

**Step 4: Run test to verify it passes**
Run: `pytest tests/test_cli.py -v`
Expected: All CLI tests pass.

**Step 5: Commit**
`git commit -am "feat: implement CLI commands for pack build, export, and import"`

---

### Task 5: HTTP API Endpoints Integration

**Files:**
- Modify: `src/local_rag_core/interfaces/api.py`
- Modify: `tests/test_api.py`

**Step 1: Write the failing test**
Append to `tests/test_api.py`:

```python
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
    import shutil
    from local_rag_core.packs.manager import PackManager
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
```

**Step 2: Run test to verify it fails**
Run: `pytest tests/test_api.py::test_api_pack_build_export_import -v`
Expected: Fail (status_code == 404).

**Step 3: Write implementation in api.py**
Define request schemas and implement the three API endpoints inside `src/local_rag_core/interfaces/api.py`:

```python
class PackBuildRequest(BaseModel):
    pack_id: str
    source_dir: str
    name: str
    domain: Optional[str] = None
    description: Optional[str] = None

class PackExportRequest(BaseModel):
    pack_id: str
    output_path: Optional[str] = None

class PackImportRequest(BaseModel):
    archive_path: str

@app.post("/packs/build")
def build_pack_endpoint(body: PackBuildRequest):
    """Compiles a documentation source directory into a self-contained pack."""
    target_dir = Path(body.source_dir)
    if not target_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Source directory does not exist: {body.source_dir}"
        )
        
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        pack_path = manager.build_pack(
            pack_id=body.pack_id,
            source_dir=target_dir,
            name=body.name,
            domain=body.domain,
            description=body.description
        )
        return {"status": "success", "path": str(pack_path)}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Build failed: {e}"
        )

@app.post("/packs/export")
def export_pack_endpoint(body: PackExportRequest):
    """Bundles an installed pack directory into a tarball archive."""
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        output_path = Path(body.output_path) if body.output_path else None
        archive_path = manager.export_pack(body.pack_id, output_path=output_path)
        return {"status": "success", "archive_path": str(archive_path)}
    except FileNotFoundError as fnf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(fnf)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Export failed: {e}"
        )

@app.post("/packs/import")
def import_pack_endpoint(body: PackImportRequest):
    """Decompresses and registers a pack archive into the local library."""
    archive_path = Path(body.archive_path)
    if not archive_path.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Archive file does not exist: {body.archive_path}"
        )
        
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        pack_path = manager.import_pack(archive_path)
        return {"status": "success", "path": str(pack_path)}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Import failed: {e}"
        )
```

**Step 4: Run test to verify it passes**
Run: `pytest tests/test_api.py -v`
Expected: All API tests pass.

**Step 5: Commit**
`git commit -am "feat: implement HTTP endpoints for pack build, export, and import"`

---
