import fnmatch
import json
import shutil
import tempfile
from pathlib import Path

from local_rag_core.config import (
    ALLOW_MODEL_DOWNLOAD,
    DB_PATH,
    DEVICE,
    EMBEDDING_MODEL,
    PACKS_DIR,
    PRIVATE_KB_DIR,
    PROJECT_ROOT,
    ZVEC_DIR,
)
from local_rag_core.db.fts import (
    delete_chunks,
    delete_pack_chunks,
    store_chunks,
)
from local_rag_core.db.sqlite import db_session, init_db, log_audit
from local_rag_core.embeddings.bge_m3 import BgeM3Embedder
from local_rag_core.ingest.chunker import Chunker
from local_rag_core.ingest.markdown_loader import MarkdownLoader
from local_rag_core.ingest.text_loader import TextLoader
from local_rag_core.packs.registry import PackRegistry
from local_rag_core.schemas import Chunk, PackManifest
from local_rag_core.security.permissions import (
    extract_pack_archive,
    managed_pack_path,
    should_ignore,
    validate_pack_id,
)
from local_rag_core.vector.zvec_store import ZvecStore


class PackManager:
    def __init__(
        self, 
        db_path: Path = DB_PATH,
        vector_store: ZvecStore | None = None,
        embedder: BgeM3Embedder | None = None
    ):
        self.db_path = db_path
        self.registry = PackRegistry(db_path)
        self.md_loader = MarkdownLoader()
        self.txt_loader = TextLoader()
        self.chunker = Chunker()
        vector_dir = (
            ZVEC_DIR
            if db_path == DB_PATH
            else db_path.parent / f"{db_path.stem}.zvec"
        )
        self.vector_store = vector_store or ZvecStore(base_dir=vector_dir)
        self.embedder = embedder or BgeM3Embedder(
            model_name=EMBEDDING_MODEL,
            device=DEVICE,
            allow_download=ALLOW_MODEL_DOWNLOAD,
        )
        self.private_kb_dir = db_path.parent / "private_kb" if db_path != DB_PATH else PRIVATE_KB_DIR
        self.packs_dir = db_path.parent / "packs" if db_path != DB_PATH else PACKS_DIR

    def ingest_path(self, target_path: Path, pack_id: str, source_type: str = "private") -> int:
        """Loads, chunks, and indexes md/txt files in target_path under a registered pack."""
        validate_pack_id(pack_id)
        if source_type not in ("private", "pack", "private_project", "source_code_index"):
            raise ValueError(
                "source_type must be 'private', 'pack', 'private_project', or 'source_code_index'"
            )
        requested_path = Path(target_path)
        if requested_path.is_symlink():
            raise ValueError("ingest target must not be a symbolic link")
        target_path = requested_path.resolve()
        if not target_path.exists():
            raise FileNotFoundError(f"Target path does not exist: {target_path}")

        # Check if the pack is already registered
        pack = self.registry.get_pack(pack_id)
        if not pack:
            # Auto-register a default manifest for convenience
            manifest_data = PackManifest(
                pack_id=pack_id,
                name=f"Auto-registered pack {pack_id}",
                source_type=source_type,
                status="enabled"
            )
            # Create a virtual manifest path in the designated storage directory
            if source_type in ("private", "private_project", "source_code_index"):
                manifest_dir = managed_pack_path(
                    self.private_kb_dir,
                    pack_id,
                )
            else:
                manifest_dir = managed_pack_path(self.packs_dir, pack_id)
            manifest_path = manifest_dir / "manifest.json"
            
            # If manifest doesn't exist, we can write it or just register directly
            if not manifest_path.exists():
                manifest_path.parent.mkdir(parents=True, exist_ok=True)
                with open(manifest_path, "w", encoding="utf-8") as f:
                    json.dump(manifest_data.model_dump(), f, indent=2)
                    
            pack = self.registry.register_pack(manifest_path)
        elif pack.source_type != source_type:
            raise ValueError(
                f"pack_id '{pack_id}' is already registered as "
                f"'{pack.source_type}', not '{source_type}'"
            )

        # Source code indexing excludes runtime data and generated directories.
        SOURCE_CODE_IGNORE_PATTERNS = [
            "storage/**",
            "data/**",
            ".local_llm_out/**",
            "*.pyc",
            "*.pyo",
            "*.so",
            "*.dll",
            "*.exe",
        ]

        def _should_ignore_for_ingest(p: Path) -> bool:
            if should_ignore(p):
                return True
            if source_type != "source_code_index":
                return False
            path_str = str(p.resolve())
            rel_str = str(p.relative_to(target_path)) if not p.samefile(target_path) else p.name
            for pattern in SOURCE_CODE_IGNORE_PATTERNS:
                if fnmatch.fnmatch(path_str, pattern) or fnmatch.fnmatch(rel_str, pattern):
                    return True
                for part in p.parts:
                    if fnmatch.fnmatch(part, pattern.replace("**/**", "").replace("**", "").replace("*", "")):
                        return False
            return False

        # Gather files to ingest
        files_to_process: list[Path] = []
        if target_path.is_file():
            if not _should_ignore_for_ingest(target_path):
                files_to_process.append(target_path)
        else:
            for p in target_path.rglob("*"):
                if p.is_file() and not p.is_symlink():
                    # Skip auto-generated manifest files
                    if p.name.startswith("manifest_") and p.name.endswith(".json"):
                        continue
                    # Check if the file or any of its parent folders are ignored
                    if not _should_ignore_for_ingest(p):
                        files_to_process.append(p)

        # Supported code/config/text extensions
        SUPPORTED_CODE_EXTENSIONS = {
            ".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs", ".java", ".c", ".cpp",
            ".h", ".hpp", ".html", ".css", ".json", ".yaml", ".yml", ".sh", ".bat",
            ".ps1", ".sql", ".ini", ".toml", ".dockerfile"
        }

        all_chunks: list[Chunk] = []
        for file_path in files_to_process:
            suffix = file_path.suffix.lower()
            if suffix in (".md", ".markdown"):
                loader = self.md_loader
            elif suffix in (".txt", ".text") or ((source_type == "private_project" or source_type == "source_code_index") and suffix in SUPPORTED_CODE_EXTENSIONS):
                loader = self.txt_loader
            else:
                continue # Skip unsupported formats

            try:
                documents = loader.load(file_path)
                for doc in documents:
                    chunks = self.chunker.chunk_document(doc, pack_id, source_type)
                    all_chunks.extend(chunks)
            except Exception as e:
                # Log load error but continue processing other files
                print(f"Error loading {file_path}: {e}")

        desired_chunk_ids = {chunk.chunk_id for chunk in all_chunks}
        stale_chunk_ids = []
        with db_session(self.db_path) as conn:
            existing_rows = conn.execute(
                "SELECT chunk_id, source_path FROM chunks WHERE pack_id = ?",
                (pack_id,),
            ).fetchall()
        for row in existing_rows:
            source_path = row["source_path"]
            if not source_path:
                continue
            existing_source = Path(source_path)
            try:
                existing_source = existing_source.resolve()
            except OSError:
                pass
            if target_path.is_file():
                is_in_target = existing_source == target_path
            else:
                try:
                    existing_source.relative_to(target_path)
                    is_in_target = True
                except ValueError:
                    is_in_target = False
            if is_in_target and row["chunk_id"] not in desired_chunk_ids:
                stale_chunk_ids.append(row["chunk_id"])

        if stale_chunk_ids:
            delete_chunks(self.db_path, stale_chunk_ids)
            self.vector_store.delete(pack_id, stale_chunk_ids)

        # Write to databases
        chunks_inserted = store_chunks(self.db_path, all_chunks)

        # Index chunks in vector store if we generated any chunks
        if all_chunks:
            chunk_ids = [c.chunk_id for c in all_chunks]
            chunk_texts = [c.text for c in all_chunks]
            chunk_metadata = [
                {
                    "title": c.title,
                    "section": c.section,
                    "source_path": c.source_path,
                    "url": c.url,
                    "page": c.page
                }
                for c in all_chunks
            ]
            vectors = self.embedder.embed_texts(chunk_texts)
            self.vector_store.add(pack_id, chunk_ids, vectors, chunk_metadata)

        # Write audit log
        with db_session(self.db_path) as conn:
            log_audit(
                conn=conn,
                action="ingest_path",
                target=pack_id,
                payload={
                    "path": str(target_path),
                    "files_processed_count": len(files_to_process),
                    "chunks_generated": len(all_chunks),
                    "chunks_inserted": chunks_inserted
                }
            )

        return chunks_inserted

    def build_pack(
        self,
        pack_id: str,
        source_dir: Path,
        name: str,
        domain: str | None = None,
        description: str | None = None
    ) -> Path:
        """Compiles a documentation source directory into a self-contained pack folder."""
        validate_pack_id(pack_id)
        source_dir = Path(source_dir).resolve()
        if not source_dir.is_dir():
            raise ValueError(f"source_dir must be an existing directory: {source_dir}")

        # Get target pack path
        packs_dir_path = getattr(self, "packs_dir", PACKS_DIR)
        pack_path = managed_pack_path(packs_dir_path, pack_id)
        if source_dir == pack_path or pack_path in source_dir.parents:
            raise ValueError("source_dir must not be inside the target pack")
        excluded_roots = [
            Path(self.packs_dir).resolve(),
            Path(self.private_kb_dir).resolve(),
            (self.db_path.parent / "zvec").resolve(),
        ]
        source_files = []
        for path in source_dir.rglob("*"):
            if not path.is_file() or path.is_symlink() or should_ignore(path):
                continue
            resolved_path = path.resolve()
            if any(
                resolved_path == root or root in resolved_path.parents
                for root in excluded_roots
            ):
                continue
            source_files.append(path)

        if pack_path.exists():
            shutil.rmtree(pack_path)
        pack_path.mkdir(parents=True, exist_ok=True)
        
        # Copy source files to sources/
        sources_dir = pack_path / "sources"
        sources_dir.mkdir(parents=True, exist_ok=True)
        for path in source_files:
            rel_path = path.relative_to(source_dir)
            dest = sources_dir / rel_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
                
        # Write manifest.json
        manifest = PackManifest(
            pack_id=pack_id,
            name=name,
            source_type="pack",
            domain=domain,
            description=description,
            embedding_model=(
                "mock"
                if self.embedder.force_mock
                else self.embedder.model_name
            ),
            status="enabled"
        )
        with open(pack_path / "manifest.json", "w", encoding="utf-8") as f:
            json.dump(manifest.model_dump(), f, indent=2)
            
        # Initialize pack chunks.sqlite
        pack_db_path = pack_path / "chunks.sqlite"
        if pack_db_path.exists():
            pack_db_path.unlink()
        init_db(pack_db_path)
        
        # Register in localized database first to prevent foreign key errors and auto-registration
        local_registry = PackRegistry(pack_db_path)
        local_registry.register_pack(pack_path / "manifest.json")
        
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
        pack_db_path = pack_path / "chunks.sqlite"
        
        # 1. Read chunks from pack database
        chunks_to_insert = []
        with db_session(pack_db_path) as conn:
            rows = conn.execute("SELECT * FROM chunks WHERE pack_id = ?", (pack_id,)).fetchall()
            for r in rows:
                chunks_to_insert.append(Chunk(**dict(r)))
                
        # 2. Insert into global database
        delete_pack_chunks(self.db_path, pack_id)
        self.vector_store.delete_pack(pack_id)

        if chunks_to_insert:
            store_chunks(self.db_path, chunks_to_insert)
            chunk_ids = [chunk.chunk_id for chunk in chunks_to_insert]
            vectors = self.embedder.embed_texts(
                [chunk.text for chunk in chunks_to_insert]
            )
            metadata = [
                {
                    "title": chunk.title,
                    "section": chunk.section,
                    "source_path": chunk.source_path,
                    "url": chunk.url,
                    "page": chunk.page,
                }
                for chunk in chunks_to_insert
            ]
            self.vector_store.add(
                pack_id,
                chunk_ids,
                vectors,
                metadata,
            )

    def export_pack(self, pack_id: str, output_path: Path | None = None) -> Path:
        """Archives an installed pack directory into a tarball archive."""
        validate_pack_id(pack_id)
        packs_dir_path = getattr(self, "packs_dir", PACKS_DIR)
        pack_path = managed_pack_path(packs_dir_path, pack_id)
        if not pack_path.exists():
            raise FileNotFoundError(f"Pack '{pack_id}' is not installed at {pack_path}")
            
        if output_path is None:
            exports_dir = PROJECT_ROOT / "exports"
            exports_dir.mkdir(exist_ok=True)
            output_path = exports_dir / f"{pack_id}.tar.gz"
            
        output_path = Path(output_path)
        if not output_path.name.endswith(".tar.gz"):
            raise ValueError("pack export output must end with .tar.gz")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # shutil.make_archive takes base_name (without suffix) and format
        base_name = str(output_path.parent / output_path.name.replace(".tar.gz", ""))
        archive_file = shutil.make_archive(base_name, "gztar", root_dir=pack_path)
        
        # make_archive appends extension, rename if necessary to match output_path
        if archive_file != str(output_path):
            shutil.move(archive_file, output_path)
            
        return output_path

    def import_pack(self, archive_path: Path) -> Path:
        """Extracts a pack archive, registers it globally, and merges chunk/vector data."""
        archive_path = Path(archive_path)
        if not archive_path.exists():
            raise FileNotFoundError(f"Archive not found: {archive_path}")
            
        # Decompress to a temp dir first to read manifest
        temp_dir = Path(tempfile.mkdtemp())
        try:
            extract_pack_archive(archive_path, temp_dir)
            
            manifest_file = temp_dir / "manifest.json"
            if not manifest_file.exists():
                raise FileNotFoundError("Archive contains no manifest.json file.")
                
            with open(manifest_file, encoding="utf-8") as f:
                manifest_data = json.load(f)
                manifest = PackManifest.model_validate(manifest_data)
                pack_id = validate_pack_id(manifest.pack_id)
                if manifest.source_type != "pack":
                    raise ValueError("imported manifest source_type must be 'pack'")

            pack_db_path = temp_dir / "chunks.sqlite"
            if not pack_db_path.is_file():
                raise ValueError("archive contains no chunks.sqlite database")
            try:
                with db_session(pack_db_path) as conn:
                    conn.execute(
                        "SELECT chunk_id FROM chunks WHERE pack_id = ? LIMIT 1",
                        (pack_id,),
                    ).fetchone()
            except Exception as exc:
                raise ValueError(
                    "archive contains an invalid chunks.sqlite database"
                ) from exc

            # Copy to packs_dir
            packs_dir_path = getattr(self, "packs_dir", PACKS_DIR)
            pack_path = managed_pack_path(packs_dir_path, pack_id)
            if pack_path.exists():
                shutil.rmtree(pack_path)
            shutil.copytree(temp_dir, pack_path)

            # Refresh the self-contained registry paths for this installation.
            local_registry = PackRegistry(pack_path / "chunks.sqlite")
            local_registry.register_pack(pack_path / "manifest.json")

            # Register in global registry
            self.registry.register_pack(pack_path / "manifest.json")
            # Merge chunks and vectors
            self._merge_pack_data(pack_id, pack_path)
            
            return pack_path
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
