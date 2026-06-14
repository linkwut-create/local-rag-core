from local_rag_core.db.sqlite import init_db
from local_rag_core.embeddings.bge_m3 import BgeM3Embedder
from local_rag_core.packs.registry import PackRegistry
from local_rag_core.retrieve.router import QueryRouter


def test_query_routing_keyword_and_semantic(temp_db_path, temp_dir):
    # Initialize DB
    init_db(temp_db_path)
    registry = PackRegistry(temp_db_path)
    
    # 1. Create and register FastAPI pack
    fastapi_manifest_path = temp_dir / "fastapi_manifest.json"
    with open(fastapi_manifest_path, "w", encoding="utf-8") as f:
        f.write('''{
            "pack_id": "fastapi_docs",
            "name": "FastAPI Web Framework",
            "source_type": "pack",
            "domain": "web",
            "description": "FastAPI documentation snip for backend web API endpoints and background tasks workers",
            "status": "enabled"
        }''')
    registry.register_pack(fastapi_manifest_path)
    
    # 2. Create and register Rust pack
    rust_manifest_path = temp_dir / "rust_manifest.json"
    with open(rust_manifest_path, "w", encoding="utf-8") as f:
        f.write('''{
            "pack_id": "rust_docs",
            "name": "Rust Programming Language",
            "source_type": "pack",
            "domain": "systems",
            "description": "Rust language reference for safety check memory management and compile concurrency rules",
            "status": "enabled"
        }''')
    registry.register_pack(rust_manifest_path)

    # 3. Create query router
    embedder = BgeM3Embedder(force_mock=True)
    router = QueryRouter(db_path=temp_db_path, embedder=embedder)
    
    # Test keyword routing
    routed_fastapi_kw = router.route_query("fastapi backend development")
    assert "fastapi_docs" in routed_fastapi_kw
    assert "rust_docs" not in routed_fastapi_kw
    
    # Test keyword routing for systems
    routed_rust_kw = router.route_query("systems concurrency")
    assert "rust_docs" in routed_rust_kw
    assert "fastapi_docs" not in routed_rust_kw
    
    # Test semantic routing (since mock embedder is used, query matching words is required,
    # but the router's semantic check computes cosine similarity between mock embedding vectors.
    # Because BgeM3Embedder in mock mode generates identical mock embedding vectors for identical queries,
    # let's verify routing behaves correctly for overlapping queries or simple queries).
    routed_fastapi_sem = router.route_query("API endpoints background tasks")
    assert "fastapi_docs" in routed_fastapi_sem
    
    routed_rust_sem = router.route_query("memory management safety check")
    assert "rust_docs" in routed_rust_sem
    
    # Test no match
    routed_none = router.route_query("completely irrelevant query about cooking food recipe")
    assert routed_none == []
