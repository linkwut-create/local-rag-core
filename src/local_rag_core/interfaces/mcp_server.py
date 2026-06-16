"""local-rag-core MCP server using the low-level mcp SDK.

This implementation avoids FastMCP's stdio transport path, which was observed to
close the write stream on Windows when returning structured data containing lists
of dictionaries. The low-level mcp.server.Server with stdio_server has proven
stable for the same payload shapes.
"""

import asyncio
import json

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from local_rag_core.config import DB_PATH
from local_rag_core.db.sqlite import db_session, init_db
from local_rag_core.packs.manager import PackManager
from local_rag_core.retrieve.hybrid import RetrieverService

mcp = Server("local-rag-core")


def _json_response(data: dict) -> list[TextContent]:
    """Serialize a dict response into a single MCP TextContent."""
    return [TextContent(type="text", text=json.dumps(data, ensure_ascii=False, default=str))]


@mcp.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Dispatch MCP tool calls to the appropriate handler."""
    if name == "kb.health":
        return _json_response(_kb_health())
    if name == "kb.list_packs":
        return _json_response(_kb_list_packs())
    if name == "kb.search":
        return _json_response(_kb_search(arguments))
    if name == "kb.get_chunk":
        return _json_response(_kb_get_chunk(arguments))
    return _json_response({"error": f"Unknown tool: {name}"})


@mcp.list_tools()
async def list_tools() -> list[Tool]:
    """Declare the tools exposed by this server."""
    return [
        Tool(
            name="kb.health",
            description="Checks the health of the database and indexing systems.",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="kb.list_packs",
            description="Lists all registered documentation packs and private knowledge bases.",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="kb.search",
            description="Performs a hybrid, semantic, or keyword search across the knowledge library.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query."},
                    "limit": {"type": "integer", "default": 8, "description": "Maximum results to return."},
                    "mode": {"type": "string", "default": "hybrid", "enum": ["hybrid", "semantic", "keyword"], "description": "Search mode."},
                    "no_private": {"type": "boolean", "default": False, "description": "Exclude private files from search."},
                    "scope_packs": {"type": "array", "items": {"type": "string"}, "default": None, "description": "Limit search to these pack IDs."},
                    "rerank": {"type": "string", "default": "none", "enum": ["none", "bge"], "description": "Rerank mode."},
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="kb.get_chunk",
            description="Retrieves full details and text contents of a single chunk by ID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "chunk_id": {"type": "string", "description": "Unique chunk ID."},
                },
                "required": ["chunk_id"],
            },
        ),
    ]


def _kb_health() -> dict:
    """Checks the health of the database and indexing systems."""
    try:
        init_db(DB_PATH)
        with db_session(DB_PATH) as conn:
            pack_count = conn.execute("SELECT count(*) as count FROM packs").fetchone()["count"]
            chunk_count = conn.execute("SELECT count(*) as count FROM chunks").fetchone()["count"]
            audit_count = conn.execute("SELECT count(*) as count FROM audit_log").fetchone()["count"]

        return {
            "status": "OK",
            "db_path": str(DB_PATH),
            "registered_packs": pack_count,
            "indexed_chunks": chunk_count,
            "audit_log_records": audit_count,
        }
    except Exception as e:
        return {"status": "ERROR", "error": str(e)}


def _kb_list_packs() -> dict:
    """Lists all registered documentation packs and private knowledge bases."""
    try:
        init_db(DB_PATH)
        manager = PackManager(DB_PATH)
        packs = manager.registry.list_packs()
        return {"packs": [p.model_dump() for p in packs]}
    except Exception as e:
        return {"packs": [], "error": str(e)}


def _kb_search(arguments: dict) -> dict:
    """Performs a hybrid, semantic, or keyword search across the knowledge library."""
    query = arguments.get("query", "")
    limit = arguments.get("limit", 8)
    mode = arguments.get("mode", "hybrid")
    no_private = arguments.get("no_private", False)
    scope_packs = arguments.get("scope_packs")
    rerank = arguments.get("rerank", "none")

    if mode not in ("hybrid", "semantic", "keyword"):
        return {"results": [], "error": "mode must be 'hybrid', 'semantic', or 'keyword'"}
    if rerank not in ("none", "bge"):
        return {"results": [], "error": "rerank must be 'none' or 'bge'"}

    try:
        init_db(DB_PATH)
        retriever = RetrieverService(db_path=DB_PATH)
        results = retriever.search(
            query=query,
            limit=limit,
            mode=mode,
            scope_private=not no_private,
            scope_packs=scope_packs,
            rerank=rerank,
        )
        return {"results": [r.model_dump() for r in results]}
    except Exception as e:
        return {"results": [], "error": str(e)}


def _kb_get_chunk(arguments: dict) -> dict:
    """Retrieves full details and text contents of a single chunk by ID."""
    chunk_id = arguments.get("chunk_id", "")
    try:
        init_db(DB_PATH)
        with db_session(DB_PATH) as conn:
            row = conn.execute("SELECT * FROM chunks WHERE chunk_id = ?", (chunk_id,)).fetchone()

        if not row:
            return {"chunk_id": chunk_id, "error": f"Chunk '{chunk_id}' not found."}

        return dict(row)
    except Exception as e:
        return {"chunk_id": chunk_id, "error": str(e)}


async def main() -> None:
    """Run the stdio MCP server."""
    async with stdio_server() as (read_stream, write_stream):
        await mcp.run(read_stream, write_stream, mcp.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
