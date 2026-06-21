# MCP Integration Guide

local-rag-core exposes 4 read-only MCP tools. The configured AI coding tools
(Claude Code, Codex, Gemini CLI, and OpenCode) connect to the same knowledge
base.

## Registered Tools

| Tool | Purpose |
|------|---------|
| `kb.health` | Database health, pack counts, chunk counts |
| `kb.list_packs` | List all registered packs with metadata |
| `kb.search` | Keyword/semantic/hybrid search with attribution |
| `kb.get_chunk` | Full chunk content by ID |

All tools are **read-only**. No ingest, delete, reindex, or write operations
are exposed through MCP. Use CLI (`rag ...`) or HTTP API for writes.

## Claude Code

You can register the server at the **project level** (recommended when working
inside `local-rag-core`) or at the user level.

This Windows machine pins the MCP server to the Python runtime that has
`local-rag-core` and the `mcp` SDK installed:

```text
C:\Users\Zero\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe
```

When migrating to another machine, replace this with that machine's verified
Python path and run `python scripts/ops_verify.py --skip-eval`.

### Project-level config (recommended)

**Config file:** `C:\Users\Zero\local-rag-core\.mcp.json`

```json
{
  "mcpServers": {
    "local-rag-core": {
      "type": "stdio",
      "command": "C:\\Users\\Zero\\AppData\\Local\\hermes\\hermes-agent\\venv\\Scripts\\python.exe",
      "args": ["-m", "local_rag_core.interfaces.mcp_server"],
      "cwd": "C:\\Users\\Zero\\local-rag-core"
    }
  }
}
```

**Status:** Created. Claude Code auto-starts the server when entering this directory.

### User-level config

**Config file:** `~/.claude/mcp.json`

```json
"local-rag-core": {
    "command": "C:\\Users\\Zero\\AppData\\Local\\hermes\\hermes-agent\\venv\\Scripts\\python.exe",
    "args": ["-m", "local_rag_core.interfaces.mcp_server"],
    "cwd": "C:\\Users\\Zero\\local-rag-core"
}
```

**Status:** Configured. Restart Claude Code to activate.

**Pre-modification workflow** (CLAUDE.md):
1. `kb.health` + `kb.list_packs`
2. `kb.search "<topic>"` for relevant context
3. Summarize findings before proposing changes

### Optional project skill and hook

The repository includes a Claude Code project skill:

```text
.claude/skills/local-rag-core-maintainer/SKILL.md
```

Use it for code changes, docs changes, MCP integration work, release checks, or
backup/restore maintenance in this repository. The skill records the required
MCP pre-check, read-only boundaries, no-modify zones, verification lanes, and
privacy checks.

The local hook in `.claude/settings.local.json` calls this script through the
machine's verified Python runtime:

```text
scripts/hooks/local_rag_core_skill_gate.py
```

on `UserPromptSubmit`. It is advisory only: it never blocks prompts, never
edits files, and never touches knowledge-base data. Its purpose is to remind
Claude Code to use the project skill and MCP pre-check before maintenance work.

## Codex (OpenAI)

**Config file:** `~/.codex/config.toml`

```toml
[mcp_servers.local-rag-core]
command = "C:\\Users\\Zero\\AppData\\Local\\hermes\\hermes-agent\\venv\\Scripts\\python.exe"
args = ['-m', 'local_rag_core.interfaces.mcp_server']
cwd = 'C:\Users\Zero\local-rag-core'
startup_timeout_sec = 60
tool_timeout_sec = 120
```

**Status:** Configured. Restart Codex session to activate.

### Codex CLI on Windows PowerShell

PowerShell may prefer the `codex.ps1` shim and block it when script execution is
restricted. Use the `.cmd` shim for CLI checks:

```powershell
E:\npm-global\codex.cmd mcp list
```

If the CLI is launched from a sandboxed or alternate runtime, first point it at
the active Codex home:

```powershell
$env:CODEX_HOME = "D:\AIProjects\cache\.codex"
E:\npm-global\codex.cmd mcp get local-rag-core
```

The project also keeps a machine-local `.codex/config.toml` with the same
`local-rag-core` MCP entry. That directory is ignored by git because it contains
local runtime configuration.

## Gemini CLI

**Config file:** `~/.gemini/settings.json`

```json
"local-rag-core": {
    "command": "C:\\Users\\Zero\\AppData\\Local\\hermes\\hermes-agent\\venv\\Scripts\\python.exe",
    "args": ["-m", "local_rag_core.interfaces.mcp_server"],
    "cwd": "C:\\Users\\Zero\\local-rag-core"
}
```

**Status:** Configured. Restart Gemini CLI to activate.

## OpenCode

**Config file:** `~/.opencode/config.json`

```json
"local-rag-core": {
    "command": "C:\\Users\\Zero\\AppData\\Local\\hermes\\hermes-agent\\venv\\Scripts\\python.exe",
    "args": ["-m", "local_rag_core.interfaces.mcp_server"],
    "cwd": "C:\\Users\\Zero\\local-rag-core"
}
```

**Status:** Configured. Restart OpenCode to activate.

## Multi-Tool Consistency

All configured tools query the same SQLite database and Zvec index. Because:
- Chunk IDs are content-hash stable
- Scores are computed deterministically per backend
- Pack enable/disable state is shared

…different tools will receive identical results for the same query and scope.

## Server Startup

Manual start (for testing):
```bash
cd C:\Users\Zero\local-rag-core
C:\Users\Zero\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe -m local_rag_core.interfaces.mcp_server
```

The server communicates via stdio (MCP protocol). No network port is opened.

## HTTP API (Alternative)

If an MCP client is unavailable, tools can also query via HTTP:
```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/packs
curl -X POST http://127.0.0.1:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query":"fastapi background tasks","limit":5,"mode":"hybrid"}'
```
