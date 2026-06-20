import json
from pathlib import Path

import typer

from local_rag_core.config import DB_PATH
from local_rag_core.db.sqlite import db_session, init_db
from local_rag_core.packs.manager import PackManager
from local_rag_core.retrieve.hybrid import RetrieverService

app = typer.Typer(help="local-rag-core CLI tool")
pack_app = typer.Typer(help="Manage documentation packs and private knowledge bases")
app.add_typer(pack_app, name="pack")
project_app = typer.Typer(help="Manage local code projects in knowledge base")
app.add_typer(project_app, name="project")
@app.command("health")
def health(
    strict: bool = typer.Option(
        False, "--strict",
        help="Require all backends to be real (non-fallback). Exits non-zero on fallback.",
    ),
):
    """Checks the health of the database and index systems.

    With --strict, verifies no mock/simple_flat fallback is active,
    MCP/API dependencies are available, and database is OK.
    Exits with code 1 if strict readiness fails.
    """
    try:
        init_db(DB_PATH)
        from local_rag_core.diagnostics import get_system_status
        status = get_system_status(DB_PATH)

        typer.echo(f"Database: {status['database']}")
        typer.echo(f"FTS5: {status['fts5']}")
        typer.echo(f"Embedding backend: {status['embedding_backend']}")
        typer.echo(f"Vector backend: {status['vector_backend']}")
        typer.echo(f"Reranker backend: {status['reranker_backend']}")
        typer.echo(f"Model source: {status['model_source']}")
        typer.echo(f"ModelScope available: {status['modelscope_available']}")
        typer.echo(f"MCP dependency: {status['mcp_dependency']}")
        typer.echo(f"API dependency: {status['api_dependency']}")
        typer.echo(f"Registered packs: {status['registered_packs']}")
        typer.echo(f"Indexed chunks: {status['indexed_chunks']}")
        typer.echo(f"Disabled packs: {status['disabled_packs']}")
        typer.echo(
            "Pack status counts: "
            f"{json.dumps(status['pack_status_counts'], sort_keys=True)}"
        )
        typer.echo(
            "Pack source type counts: "
            f"{json.dumps(status['pack_source_type_counts'], sort_keys=True)}"
        )
        typer.echo(
            "Chunk source type counts: "
            f"{json.dumps(status['chunk_source_type_counts'], sort_keys=True)}"
        )
        typer.echo(f"Latest pack update: {status['latest_pack_update']}")
        typer.echo(f"Latest chunk created: {status['latest_chunk_created']}")
        typer.echo(f"Latest audit action: {status['latest_audit_action']}")
        typer.echo(f"Latest audit target: {status['latest_audit_target']}")
        typer.echo(f"Latest audit at: {status['latest_audit_at']}")

        if strict:
            typer.echo()
            typer.echo("--- Strict Readiness ---")
            for name in ["embedding_diag", "vector_diag", "reranker_diag"]:
                diag = status.get(name, {})
                if diag:
                    for k, v in diag.items():
                        typer.echo(f"  {name}.{k}: {v}")
            typer.echo(f"Allow fallback: {status.get('allow_fallback', 'N/A')}")
            typer.echo(f"Strict ready: {status.get('strict_ready', False)}")
            failures = status.get("strict_failures", [])
            if failures:
                typer.echo(f"Strict failures: {failures}")
                raise typer.Exit(code=1)
            typer.echo("All strict checks passed.")

    except typer.Exit:
        raise
    except Exception as e:
        typer.echo(f"System Health: ERROR ({e})", err=True)
        raise typer.Exit(code=1)


@app.command("paths")
def paths(
    audit: bool = typer.Option(False, "--audit", help="Audit all stored paths for portability issues."),
    remap_from: str = typer.Option(None, "--from", help="Old path prefix to remap."),
    remap_to: str = typer.Option(None, "--to", help="New path prefix for remapping."),
    dry_run: bool = typer.Option(True, "--dry-run/--apply", help="Preview changes without writing."),
):
    """Audit and remap pack paths for cross-machine portability.

    Examples:
        rag paths --audit
        rag paths --from "C:/old/root" --to "D:/new/root" --dry-run
        rag paths --from "C:/old/root" --to "D:/new/root" --apply
    """
    import sqlite3
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    if audit:
        typer.echo("=== Path Audit ===")
        typer.echo()
        packs = conn.execute("SELECT pack_id, path, source_type FROM packs ORDER BY pack_id").fetchall()
        paths_found = {}
        for p in packs:
            prefix = str(Path(p["path"]).anchor) if p["path"] else "(none)"
            paths_found[prefix] = paths_found.get(prefix, 0) + 1
            typer.echo(f"  {p['pack_id']:40s} {p['source_type']:20s} {p['path']}")

        typer.echo()
        typer.echo("Path root distribution:")
        for root, count in sorted(paths_found.items()):
            typer.echo(f"  {root}: {count} packs")

        # Also audit source_path in chunks
        distinct_roots = conn.execute(
            "SELECT DISTINCT source_path FROM chunks WHERE source_path IS NOT NULL LIMIT 200"
        ).fetchall()
        roots = set()
        for r in distinct_roots:
            sp = r["source_path"]
            if sp:
                try:
                    roots.add(str(Path(sp).anchor))
                except Exception:
                    roots.add("(unparseable)")
        typer.echo()
        typer.echo(f"Source path roots in chunks: {sorted(roots)}")
        conn.close()
        return

    if remap_from and remap_to:
        # Path already imported at module level
        remap_from = str(Path(remap_from))
        remap_to = str(Path(remap_to))

        # Count affected rows
        pack_count = conn.execute(
            "SELECT count(*) FROM packs WHERE path LIKE ?",
            (remap_from + "%",),
        ).fetchone()[0]
        chunk_count = conn.execute(
            "SELECT count(*) FROM chunks WHERE source_path LIKE ?",
            (remap_from + "%",),
        ).fetchone()[0]

        typer.echo(f"Remap: {remap_from} -> {remap_to}")
        typer.echo(f"  Packs affected: {pack_count}")
        typer.echo(f"  Chunks affected: {chunk_count}")
        typer.echo(f"  Mode: {'DRY-RUN' if dry_run else 'APPLY'}")

        if dry_run:
            # Show sample changes
            sample_packs = conn.execute(
                "SELECT pack_id, path FROM packs WHERE path LIKE ? LIMIT 5",
                (remap_from + "%",),
            ).fetchall()
            for sp in sample_packs:
                new_path = sp["path"].replace(remap_from, remap_to, 1)
                typer.echo(f"  {sp['pack_id']}: {sp['path']} -> {new_path}")
            typer.echo("  (dry-run: no changes made)")
        else:
            # Create backup first
            import shutil
            backup_path = DB_PATH.with_suffix(".sqlite.bak")
            shutil.copy2(DB_PATH, backup_path)
            typer.echo(f"  Backup created: {backup_path}")

            # Apply remapping
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.execute(
                "UPDATE packs SET path = REPLACE(path, ?, ?) WHERE path LIKE ?",
                (remap_from, remap_to, remap_from + "%"),
            )
            conn.execute(
                "UPDATE chunks SET source_path = REPLACE(source_path, ?, ?) WHERE source_path LIKE ?",
                (remap_from, remap_to, remap_from + "%"),
            )
            conn.execute("PRAGMA foreign_keys = ON")
            conn.commit()
            typer.echo("  Remapping applied.")

        conn.close()
        return

    # Default: show usage
    typer.echo("Usage: rag paths --audit | rag paths --from OLD --to NEW [--dry-run|--apply]")
    conn.close()


@app.command("integrity")
def integrity_check(
    deep: bool = typer.Option(
        False, "--deep", help="Also verify Zvec collections and chunk/vector consistency."
    ),
):
    """Run integrity checks on the knowledge base.

    Checks SQLite integrity, orphan chunks, duplicate IDs, pack paths,
    manifest validity, and source types. With --deep, also verifies
    Zvec collections.
    """

    from local_rag_core.diagnostics import check_integrity

    result = check_integrity(DB_PATH, deep=deep)

    typer.echo(f"Integrity: {'OK' if result['ok'] else 'FAILED'}")
    typer.echo()
    for check in result["checks"]:
        status_icon = "[OK]" if check["ok"] else "[FAIL]"
        typer.echo(f"  {status_icon} {check['check']}: {check['detail']}")
    typer.echo()
    typer.echo(result["summary"])

    if not result["ok"]:
        raise typer.Exit(code=1)

@pack_app.command("list")
def pack_list():
    """Lists all registered packs and private knowledge bases."""
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        packs = manager.registry.list_packs()
        
        if not packs:
            typer.echo("No packs registered yet.")
            return
            
        typer.echo(f"{'Pack ID':<25} | {'Name':<30} | {'Type':<8} | {'Status':<10}")
        typer.echo("-" * 81)
        for p in packs:
            typer.echo(f"{p.pack_id:<25} | {p.name[:30]:<30} | {p.source_type:<8} | {p.status:<10}")
    except Exception as e:
        typer.echo(f"Error listing packs: {e}", err=True)
        raise typer.Exit(code=1)

@pack_app.command("enable")
def pack_enable(pack_id: str):
    """Enables a specific pack by ID."""
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        p = manager.registry.enable_pack(pack_id)
        typer.echo(f"Pack '{pack_id}' is now enabled.")
    except Exception as e:
        typer.echo(f"Error enabling pack '{pack_id}': {e}", err=True)
        raise typer.Exit(code=1)

@pack_app.command("disable")
def pack_disable(pack_id: str):
    """Disables a specific pack by ID."""
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        p = manager.registry.disable_pack(pack_id)
        typer.echo(f"Pack '{pack_id}' is now disabled.")
    except Exception as e:
        typer.echo(f"Error disabling pack '{pack_id}': {e}", err=True)
        raise typer.Exit(code=1)

@pack_app.command("build")
def pack_build(
    pack_id: str,
    source_dir: str,
    name: str = typer.Option(..., "--name", "-n", help="Name of the pack"),
    domain: str | None = typer.Option(None, "--domain", "-d", help="Domain of the pack"),
    description: str | None = typer.Option(None, "--desc", help="Description of the pack")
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
    output: str | None = typer.Option(None, "--output", "-o", help="Path to export output (.tar.gz)")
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

@app.command("ingest")
def ingest(
    path: str,
    pack: str = typer.Option(..., "--pack", "-p", help="Pack ID to ingest under"),
    source_type: str = typer.Option("private", "--source-type", "-s", help="Source type: 'private', 'pack', 'private_project', or 'source_code_index'")
):
    """Ingests a file or directory into the knowledge base."""
    target_path = Path(path)
    if not target_path.exists():
        typer.echo(f"Error: Path does not exist: {path}", err=True)
        raise typer.Exit(code=1)
        
    if source_type not in ("private", "pack", "private_project", "source_code_index"):
        typer.echo("Error: --source-type must be 'private', 'pack', 'private_project', or 'source_code_index'", err=True)
        raise typer.Exit(code=1)
        
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        chunks_inserted = manager.ingest_path(target_path, pack_id=pack, source_type=source_type)
        typer.echo(f"Successfully ingested path: {target_path}")
        typer.echo(f"Chunks inserted/indexed: {chunks_inserted}")
    except Exception as e:
        typer.echo(f"Ingestion error: {e}", err=True)
        raise typer.Exit(code=1)

@app.command("search")
def search(
    query: str,
    limit: int = typer.Option(8, "--limit", "-l", help="Maximum results to return"),
    mode: str = typer.Option("hybrid", "--mode", "-m", help="Search mode: hybrid, semantic, or keyword"),
    no_private: bool = typer.Option(False, "--no-private", help="Exclude private files in search"),
    scope_packs: str | None = typer.Option(None, "--packs", help="Comma-separated pack IDs to search (e.g. 'pack1,pack2')"),
    rerank: str = typer.Option("none", "--rerank", help="Rerank mode: none or bge")
):
    """Performs a search (hybrid, semantic, or keyword) across the knowledge base."""
    packs_list = None
    if scope_packs:
        packs_list = [p.strip() for p in scope_packs.split(",") if p.strip()]
        
    if mode not in ("hybrid", "semantic", "keyword"):
        typer.echo("Error: --mode must be 'hybrid', 'semantic', or 'keyword'", err=True)
        raise typer.Exit(code=1)
        
    if rerank not in ("none", "bge"):
        typer.echo("Error: --rerank must be 'none' or 'bge'", err=True)
        raise typer.Exit(code=1)
        
    try:
        init_db(DB_PATH)
        retriever = RetrieverService(db_path=DB_PATH)
        results = retriever.search(
            query=query,
            limit=limit,
            mode=mode,
            scope_private=not no_private,
            scope_packs=packs_list,
            rerank=rerank
        )
        
        if not results:
            typer.echo("No results found.")
            return
            
        typer.echo(f"Found {len(results)} matches ({mode} search):\n")
        for i, res in enumerate(results, 1):
            score_info = f"Score: {res.score:.4f}"
            if res.semantic_score is not None and res.semantic_score > 0:
                score_info += f" | Semantic: {res.semantic_score:.4f}"
            if res.keyword_score is not None and res.keyword_score > 0:
                score_info += f" | Keyword: {res.keyword_score:.4f}"
            if res.rerank_score is not None and res.rerank_score > 0:
                score_info += f" | Rerank: {res.rerank_score:.4f}"
                
            typer.echo(f"[{i}] Chunk ID: {res.chunk_id} ({score_info})")
            typer.echo(f"    Source Type: {res.source_type} | Pack ID: {res.pack_id}")
            if res.title:
                typer.echo(f"    Title: {res.title}")
            if res.section:
                typer.echo(f"    Section: {res.section}")
            if res.source_path:
                typer.echo(f"    Source Path: {res.source_path}")
            typer.echo("    Text Snippet:")
            # Display first 200 chars of chunk text
            snippet = res.text.replace("\n", " ").strip()
            if len(snippet) > 200:
                snippet = snippet[:200] + "..."
            typer.echo(f"      \"{snippet}\"\n")
    except Exception as e:
        typer.echo(f"Search error: {e}", err=True)
        raise typer.Exit(code=1)

@app.command("chunk")
def chunk_get(
    action: str,
    chunk_id: str
):
    """Gets the full details and content of a single chunk."""
    if action != "get":
        typer.echo("Error: action argument must be 'get'", err=True)
        raise typer.Exit(code=1)
        
    try:
        init_db(DB_PATH)
        with db_session(DB_PATH) as conn:
            row = conn.execute("SELECT * FROM chunks WHERE chunk_id = ?", (chunk_id,)).fetchone()
            
        if not row:
            typer.echo(f"Error: Chunk '{chunk_id}' not found.", err=True)
            raise typer.Exit(code=1)
            
        typer.echo(f"Chunk ID: {row['chunk_id']}")
        typer.echo(f"Pack ID: {row['pack_id']} ({row['source_type']})")
        if row["title"]:
            typer.echo(f"Title: {row['title']}")
        if row["section"]:
            typer.echo(f"Section: {row['section']}")
        if row["source_path"]:
            typer.echo(f"Source Path: {row['source_path']}")
        if row["url"]:
            typer.echo(f"URL: {row['url']}")
        if row["page"]:
            typer.echo(f"Page: {row['page']}")
        typer.echo(f"Tokens: {row['token_count']}")
        typer.echo(f"Checksum: {row['checksum']}")
        typer.echo(f"Created: {row['created_at']}")
        typer.echo("-" * 40)
        typer.echo(row["text"])
    except Exception as e:
        typer.echo(f"Chunk retrieval error: {e}", err=True)
        raise typer.Exit(code=1)

@project_app.command("ingest")
def project_ingest(
    path: str,
    project: str = typer.Option(..., "--project", "-p", help="Project ID to register/ingest under")
):
    """Ingests a code project directory into the knowledge base as private_project."""
    target_path = Path(path)
    if not target_path.exists():
        typer.echo(f"Error: Path does not exist: {path}", err=True)
        raise typer.Exit(code=1)
        
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        chunks_inserted = manager.ingest_path(target_path, pack_id=project, source_type="private_project")
        typer.echo(f"Successfully ingested project path: {target_path}")
        typer.echo(f"Project Chunks inserted/indexed: {chunks_inserted}")
    except Exception as e:
        typer.echo(f"Project ingestion error: {e}", err=True)
        raise typer.Exit(code=1)

def run_rag_project():
    """Standalone entrypoint for the rag-project command line tool."""
    import typer
    
    def main(
        path: str,
        project: str = typer.Option(..., "--project", "-p", help="Project ID to register/ingest under")
    ):
        """Standalone tool to ingest a code project directory into the knowledge base."""
        target_path = Path(path)
        if not target_path.exists():
            typer.echo(f"Error: Path does not exist: {path}", err=True)
            raise typer.Exit(code=1)
            
        try:
            init_db(DB_PATH)
            manager = PackManager(DB_PATH)
            chunks_inserted = manager.ingest_path(target_path, pack_id=project, source_type="private_project")
            typer.echo(f"Successfully ingested project path: {target_path}")
            typer.echo(f"Project Chunks inserted/indexed: {chunks_inserted}")
        except Exception as e:
            typer.echo(f"Project ingestion error: {e}", err=True)
            raise typer.Exit(code=1)
            
    typer.run(main)

if __name__ == "__main__":
    app()


