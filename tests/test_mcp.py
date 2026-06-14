import pytest

pytest.importorskip("fastmcp")

import local_rag_core.interfaces.mcp_server as mcp_server
from local_rag_core.packs.manager import PackManager


@pytest.fixture
def mcp_db(temp_db_path, monkeypatch):
    """Fixture that configures the MCP server database path to use the temp test database."""
    monkeypatch.setattr(mcp_server, "DB_PATH", temp_db_path)
    return temp_db_path

@pytest.mark.anyio
async def test_mcp_tools_registration(mcp_db):
    """Verify that all four required read-only tools are properly registered on the FastMCP app."""
    tools = await mcp_server.mcp.list_tools()
    tool_names = {t.name for t in tools}
    expected_names = {"kb.health", "kb.list_packs", "kb.search", "kb.get_chunk"}
    assert expected_names.issubset(tool_names)

def extract_mcp_result(result):
    if result.structured_content is not None:
        if "result" in result.structured_content:
            val = result.structured_content["result"]
            if isinstance(val, list):
                return val
        return result.structured_content
    if result.content:
        import json
        return json.loads(result.content[0].text)
    return None

@pytest.mark.anyio
async def test_mcp_health_tool(mcp_db):
    """Test the kb.health tool's return values and schema."""
    tools = await mcp_server.mcp.list_tools()
    tool = next(t for t in tools if t.name == "kb.health")
    
    # Execute tool
    result = await tool.run(arguments={})
    data = extract_mcp_result(result)
    assert data is not None
    
    assert data["status"] == "OK"
    assert "registered_packs" in data
    assert "indexed_chunks" in data
    assert "audit_log_records" in data

@pytest.mark.anyio
async def test_mcp_list_packs_tool(mcp_db, temp_dir):
    """Test the kb.list_packs tool with empty registry and after ingestion."""
    tools = await mcp_server.mcp.list_tools()
    list_tool = next(t for t in tools if t.name == "kb.list_packs")
    
    # 1. Check empty
    res_empty = await list_tool.run(arguments={})
    assert extract_mcp_result(res_empty) == []
    
    # 2. Ingest some text file under a pack to create one
    doc_path = temp_dir / "test_doc.txt"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("A test document for MCP listing.")
        
    manager = PackManager(mcp_db)
    manager.ingest_path(doc_path, pack_id="mcp_pack", source_type="pack")
    
    # 3. Check registered packs list
    res_packs = await list_tool.run(arguments={})
    packs = extract_mcp_result(res_packs)
    assert len(packs) == 1
    assert packs[0]["pack_id"] == "mcp_pack"
    assert packs[0]["status"] == "enabled"

@pytest.mark.anyio
async def test_mcp_search_and_get_chunk(mcp_db, temp_dir):
    """Test search and retrieve chunk tools via MCP."""
    tools = await mcp_server.mcp.list_tools()
    search_tool = next(t for t in tools if t.name == "kb.search")
    get_chunk_tool = next(t for t in tools if t.name == "kb.get_chunk")
    
    # Ingest document
    doc_path = temp_dir / "test_mcp.md"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("# MCP Guide\n\nThis is a specific text about MCP server protocols.")
        
    manager = PackManager(mcp_db)
    manager.ingest_path(doc_path, pack_id="mcp_guide", source_type="private")
    
    # Search
    res_search = await search_tool.run(arguments={"query": "protocols", "limit": 5})
    results = extract_mcp_result(res_search)
    assert len(results) >= 1
    chunk_id = results[0]["chunk_id"]
    assert "mcp_guide" in chunk_id
    
    # Get Chunk details
    res_chunk = await get_chunk_tool.run(arguments={"chunk_id": chunk_id})
    chunk = extract_mcp_result(res_chunk)
    assert chunk["chunk_id"] == chunk_id
    assert "protocols" in chunk["text"]
