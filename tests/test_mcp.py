import json

import pytest

import local_rag_core.interfaces.mcp_server as mcp_server
from local_rag_core.packs.manager import PackManager

pytest.importorskip("mcp")


@pytest.fixture
def mcp_db(temp_db_path, monkeypatch):
    """Fixture that configures the MCP server database path to use the temp test database."""
    monkeypatch.setattr(mcp_server, "DB_PATH", temp_db_path)
    return temp_db_path


def _extract_text_content(result):
    """Extract JSON payload from a list of MCP TextContent objects."""
    assert result, "Tool returned empty result"
    assert result[0].type == "text"
    return json.loads(result[0].text)


@pytest.mark.anyio
async def test_mcp_tools_registration(mcp_db):
    """Verify that all four required read-only tools are properly registered."""
    tools = await mcp_server.list_tools()
    tool_names = {t.name for t in tools}
    expected_names = {"kb.health", "kb.list_packs", "kb.search", "kb.get_chunk"}
    assert expected_names.issubset(tool_names)


@pytest.mark.anyio
async def test_mcp_health_tool(mcp_db):
    """Test the kb.health tool's return values and schema."""
    result = await mcp_server.call_tool("kb.health", {})
    data = _extract_text_content(result)

    assert data is not None
    assert data["status"] == "OK"
    assert "registered_packs" in data
    assert "indexed_chunks" in data
    assert "audit_log_records" in data


@pytest.mark.anyio
async def test_mcp_list_packs_tool(mcp_db, temp_dir):
    """Test the kb.list_packs tool with empty registry and after ingestion."""
    # 1. Check empty
    res_empty = await mcp_server.call_tool("kb.list_packs", {})
    data_empty = _extract_text_content(res_empty)
    assert data_empty["packs"] == []

    # 2. Ingest some text file under a pack to create one
    doc_path = temp_dir / "test_doc.txt"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("A test document for MCP listing.")

    manager = PackManager(mcp_db)
    manager.ingest_path(doc_path, pack_id="mcp_pack", source_type="pack")

    # 3. Check registered packs list
    res_packs = await mcp_server.call_tool("kb.list_packs", {})
    packs = _extract_text_content(res_packs)["packs"]
    assert len(packs) == 1
    assert packs[0]["pack_id"] == "mcp_pack"
    assert packs[0]["status"] == "enabled"



@pytest.mark.anyio
async def test_mcp_exposes_exact_read_only_tool_set(mcp_db):
    """Verify MCP exposes EXACTLY four read-only tools -- no more, no less."""
    tools = await mcp_server.list_tools()
    tool_names = {t.name for t in tools}
    expected_names = {"kb.health", "kb.list_packs", "kb.search", "kb.get_chunk"}
    assert tool_names == expected_names, (
        f"MCP tool set mismatch: got {sorted(tool_names)}, expected {sorted(expected_names)}"
    )

    # Verify no write tools are present
    forbidden_verbs = [
        "ingest", "import", "export", "delete", "remove",
        "reindex", "write", "download", "project",
    ]
    for tool_name in tool_names:
        for verb in forbidden_verbs:
            assert verb not in tool_name, (
                f"Forbidden verb '{verb}' found in MCP tool name: {tool_name}"
            )
@pytest.mark.anyio
async def test_mcp_search_and_get_chunk(mcp_db, temp_dir):
    """Test search and retrieve chunk tools via MCP."""
    # Ingest document
    doc_path = temp_dir / "test_mcp.md"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("# MCP Guide\n\nThis is a specific text about MCP server protocols.")

    manager = PackManager(mcp_db)
    manager.ingest_path(doc_path, pack_id="mcp_guide", source_type="private")

    # Search
    res_search = await mcp_server.call_tool("kb.search", {"query": "protocols", "limit": 5})
    results = _extract_text_content(res_search)["results"]
    assert len(results) >= 1
    chunk_id = results[0]["chunk_id"]
    assert "mcp_guide" in chunk_id

    # Get Chunk details
    res_chunk = await mcp_server.call_tool("kb.get_chunk", {"chunk_id": chunk_id})
    chunk = _extract_text_content(res_chunk)
    assert chunk["chunk_id"] == chunk_id
    assert "protocols" in chunk["text"]
