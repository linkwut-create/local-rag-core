from local_rag_core.db.fts import search_keyword
from local_rag_core.db.sqlite import init_db
from local_rag_core.packs.manager import PackManager
from local_rag_core.retrieve.hybrid import RetrieverService
from local_rag_core.retrieve.semantic import retrieve_semantic


def test_hybrid_search_scoring_and_boosting(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    
    # 1. Create a private document
    private_doc = temp_dir / "private_philosophy.md"
    with open(private_doc, "w", encoding="utf-8") as f:
        f.write("# Private Intuition\n\nAction is the intuitive self-realization of historical life.")
        
    manager.ingest_path(
        target_path=private_doc,
        pack_id="private_thesis",
        source_type="private"
    )
    
    # 2. Create a public pack document
    pack_doc = temp_dir / "public_fastapi.md"
    with open(pack_doc, "w", encoding="utf-8") as f:
        f.write("# Background Tasks\n\nFastAPI handles background tasks using a background worker.")
        
    manager.ingest_path(
        target_path=pack_doc,
        pack_id="fastapi_docs",
        source_type="pack"
    )
    
    # Initialize RetrieverService
    retriever = RetrieverService(db_path=temp_db_path)
    
    # Test Keyword mode
    kw_results = retriever.search(query="background tasks", mode="keyword")
    assert len(kw_results) >= 1
    assert kw_results[0].pack_id == "fastapi_pack" or kw_results[0].pack_id == "fastapi_docs"
    
    # Test Semantic mode
    sem_results = retriever.search(query="intuitive self-realization", mode="semantic")
    assert len(sem_results) >= 1
    assert sem_results[0].pack_id == "private_thesis"
    
    # Test Hybrid mode combining both
    hybrid_results = retriever.search(query="intuitive self-realization background tasks", mode="hybrid")
    assert len(hybrid_results) >= 2
    
    # Verify that the private result got the +0.10 source boost
    private_chunk = next(r for r in hybrid_results if r.pack_id == "private_thesis")
    pack_chunk = next(r for r in hybrid_results if r.pack_id == "fastapi_docs")
    
    # Since private result has +0.10 boost, let's verify score calculation
    # private_chunk has semantic_score * 0.7 + keyword_score * 0.3 + 0.10
    # pack_chunk has semantic_score * 0.7 + keyword_score * 0.3 + 0.00
    assert private_chunk.score > (private_chunk.semantic_score * 0.7 + private_chunk.keyword_score * 0.3)

def test_disabled_packs_excluded_in_hybrid(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    
    doc_path = temp_dir / "rust_doc.txt"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("Rust is a systems programming language focusing on safety.")
        
    manager.ingest_path(
        target_path=doc_path,
        pack_id="rust_docs",
        source_type="pack"
    )
    
    retriever = RetrieverService(db_path=temp_db_path)
    
    # Search when enabled
    results_enabled = retriever.search("systems programming", mode="hybrid")
    assert len(results_enabled) == 1
    assert results_enabled[0].pack_id == "rust_docs"
    
    # Disable the pack
    manager.registry.disable_pack("rust_docs")
    
    # Search when disabled
    results_disabled = retriever.search("systems programming", mode="hybrid")
    assert len(results_disabled) == 0

def test_hybrid_search_query_routing(temp_db_path, temp_dir):
    manager = PackManager(temp_db_path)
    
    # 1. Register and ingest FastAPI document
    fastapi_doc = temp_dir / "fastapi_api.md"
    with open(fastapi_doc, "w", encoding="utf-8") as f:
        f.write("# FastAPI API\n\nFastAPI handles background tasks using a background worker.")
    
    # Write virtual manifest for fastapi to let Registry load metadata for routing
    fastapi_manifest = temp_dir / "manifest_fastapi_pack.json"
    with open(fastapi_manifest, "w", encoding="utf-8") as f:
        f.write('{"pack_id": "fastapi_pack", "name": "FastAPI Web Pack", "source_type": "pack", "domain": "web", "description": "api endpoints background tasks", "status": "enabled"}')
        
    manager.registry.register_pack(fastapi_manifest)
    manager.ingest_path(fastapi_doc, pack_id="fastapi_pack", source_type="pack")

    # 2. Register and ingest Rust document
    rust_doc = temp_dir / "rust_concurrency.md"
    with open(rust_doc, "w", encoding="utf-8") as f:
        f.write("# Rust Concurrency\n\nRust language reference has strict compile time concurrency rules.")
        
    rust_manifest = temp_dir / "manifest_rust_pack.json"
    with open(rust_manifest, "w", encoding="utf-8") as f:
        f.write('{"pack_id": "rust_pack", "name": "Rust Systems Pack", "source_type": "pack", "domain": "systems", "description": "safety check memory management concurrency", "status": "enabled"}')
        
    manager.registry.register_pack(rust_manifest)
    manager.ingest_path(rust_doc, pack_id="rust_pack", source_type="pack")

    # Initialize Retriever
    retriever = RetrieverService(db_path=temp_db_path)
    
    # 3. Test Routing Search for FastAPI
    # Top result should be from fastapi_pack (real embeddings may also return
    # semantically related Rust content, but FastAPI should rank highest)
    routed_fastapi_res = retriever.search("fastapi background tasks", scope_private=False, scope_packs=None)
    assert len(routed_fastapi_res) > 0
    assert routed_fastapi_res[0].pack_id == "fastapi_pack"

    # 4. Test Routing Search for Rust
    # Top result should be from rust_pack
    routed_rust_res = retriever.search("systems concurrency rules", scope_private=False, scope_packs=None)
    assert len(routed_rust_res) > 0
    assert routed_rust_res[0].pack_id == "rust_pack"

def test_no_private_excludes_private_project(temp_db_path, temp_dir):
    init_db(temp_db_path)
    manager = PackManager(temp_db_path)
    
    # Ingest a doc for pack, private, and private_project
    doc_pack = temp_dir / "pack_doc.txt"
    with open(doc_pack, "w") as f:
        f.write("Common pack documentation text.")
    manager.ingest_path(doc_pack, pack_id="pack_x", source_type="pack")
    
    doc_private = temp_dir / "private_doc.txt"
    with open(doc_private, "w") as f:
        f.write("Confidential private user notes.")
    manager.ingest_path(doc_private, pack_id="private_y", source_type="private")
    
    doc_project = temp_dir / "project_doc.txt"
    with open(doc_project, "w") as f:
        f.write("Sensitive private project codebase.")
    manager.ingest_path(doc_project, pack_id="project_z", source_type="private_project")
    
    # 1. Keyword search with scope_private=False
    kw_res = search_keyword(temp_db_path, "Common Confidential Sensitive", scope_private=False)
    for res in kw_res:
        assert res.source_type not in ("private", "private_project")
        assert res.pack_id not in ("private_y", "project_z")
        
    # Specifically, "Confidential" and "Sensitive" searches must yield nothing when private is excluded
    assert len(search_keyword(temp_db_path, "Confidential", scope_private=False)) == 0
    assert len(search_keyword(temp_db_path, "Sensitive", scope_private=False)) == 0
    
    # But should yield when scope_private=True
    assert len(search_keyword(temp_db_path, "Confidential", scope_private=True)) == 1
    assert len(search_keyword(temp_db_path, "Sensitive", scope_private=True)) == 1

    # 2. Semantic search with scope_private=False
    retriever = RetrieverService(db_path=temp_db_path)
    
    sem_res = retrieve_semantic(
        db_path=temp_db_path,
        vector_store=retriever.vector_store,
        embedder=retriever.embedder,
        query="Common Confidential Sensitive",
        scope_private=False
    )
    for res in sem_res:
        assert res.source_type not in ("private", "private_project")
        assert res.pack_id not in ("private_y", "project_z")
        
    # 3. Hybrid search with scope_private=False
    hybrid_res = retriever.search("Common Confidential Sensitive", scope_private=False, mode="hybrid")
    for res in hybrid_res:
        assert res.source_type not in ("private", "private_project")
        assert res.pack_id not in ("private_y", "project_z")


def test_semantic_scope_includes_private_and_only_selected_public_pack(
    temp_db_path, temp_dir
):
    manager = PackManager(temp_db_path)
    documents = [
        ("selected_pack", "pack", "selected semantic topic"),
        ("other_pack", "pack", "other semantic topic"),
        ("private_notes", "private", "private semantic topic"),
    ]
    for pack_id, source_type, text in documents:
        path = temp_dir / f"{pack_id}.txt"
        path.write_text(text, encoding="utf-8")
        manager.ingest_path(path, pack_id, source_type)

    retriever = RetrieverService(db_path=temp_db_path)
    results = retriever.search(
        "semantic topic",
        mode="semantic",
        scope_private=True,
        scope_packs=["selected_pack"],
        limit=10,
    )

    assert {result.pack_id for result in results} == {
        "selected_pack",
        "private_notes",
    }


def test_empty_semantic_pack_scope_with_private_disabled_returns_nothing(
    temp_db_path, temp_dir
):
    manager = PackManager(temp_db_path)
    path = temp_dir / "public.txt"
    path.write_text("public semantic topic", encoding="utf-8")
    manager.ingest_path(path, "public_pack", "pack")

    retriever = RetrieverService(db_path=temp_db_path)
    assert (
        retriever.search(
            "semantic topic",
            mode="semantic",
            scope_private=False,
            scope_packs=[],
        )
        == []
    )


def test_explicit_scope_excludes_unlisted_private_project(
    temp_db_path, temp_dir
):
    """When scope_packs is explicit, private_project packs behave like packs:
    only listed project packs are included; other projects are excluded.
    User-private notes (source_type='private') are still included when
    scope_private is True.
    """
    manager = PackManager(temp_db_path)
    documents = [
        ("target_project", "private_project", "target project documentation"),
        ("other_project", "private_project", "other project documentation"),
        ("private_notes", "private", "private user notes"),
    ]
    for pack_id, source_type, text in documents:
        path = temp_dir / f"{pack_id}.txt"
        path.write_text(text, encoding="utf-8")
        manager.ingest_path(path, pack_id, source_type)

    retriever = RetrieverService(db_path=temp_db_path)

    # Semantic search scoped to one project should not include the other project.
    sem_results = retriever.search(
        "project documentation",
        mode="semantic",
        scope_private=True,
        scope_packs=["target_project"],
        limit=10,
    )
    pack_ids = {r.pack_id for r in sem_results}
    assert "target_project" in pack_ids
    assert "other_project" not in pack_ids
    assert "private_notes" in pack_ids

    # Keyword search with the same scope excludes the unlisted project.
    kw_results = search_keyword(
        temp_db_path,
        "project documentation",
        scope_private=True,
        scope_packs=["target_project"],
        limit=10,
    )
    kw_pack_ids = {r.pack_id for r in kw_results}
    assert "target_project" in kw_pack_ids
    assert "other_project" not in kw_pack_ids

    # With scope_private=False, only the explicitly listed pack is included.
    exclusive_results = retriever.search(
        "project documentation",
        mode="semantic",
        scope_private=False,
        scope_packs=["target_project"],
        limit=10,
    )
    assert {r.pack_id for r in exclusive_results} == {"target_project"}
