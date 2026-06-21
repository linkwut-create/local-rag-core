# AI Tool Entrypoints

## Goal

`local-rag-core` is the user's personal, local background-knowledge substrate
for AI tools. Every entrypoint should retrieve the same attributed context from
the same local SQLite/Zvec backend while keeping long-term knowledge writes
explicit and controlled.

This document is the integration plan and acceptance checklist for Codex,
Claude Code, Gemini CLI, OpenCode, translator workflows, browser workflows, and
local LLM pipelines.

---

## Operating Rules

1. MCP stays read-only: only `kb.health`, `kb.list_packs`, `kb.search`, and
   `kb.get_chunk` are exposed.
2. Writes use CLI or token-gated HTTP only.
3. Browser page content is temporary by default; manual save is required before
   it enters `browser_saved`.
4. Translation terminology and historical choices should be read from
   `translator_pack` and related project docs before generation.
5. Code assistants should query project docs before code changes and cite
   `chunk_id`, `pack_id`, `source_type`, and `source_path` in their working
   context.
6. Source code index is explicit-scope only and does not replace `rg` or static
   code inspection.

---

## Common Context Format

All entrypoints should normalize retrieved context to this shape before adding
it to prompts or task notes:

```text
Retrieved local context:
- chunk_id:
- pack_id:
- source_type:
- source_path:
- score:
- excerpt:
```

This keeps Codex, Claude Code, translator prompts, browser summaries, and local
pipeline tasks debuggable with the same attribution fields.

---

## Entrypoint Matrix

| Entrypoint | Interface | Default scope | Write behavior | Acceptance check |
|---|---|---|---|---|
| Codex desktop | MCP | All enabled packs, scoped by task | No writes | Current session exposes `kb.*`; configured stdio command passes `initialize` + `tools/list` |
| Codex CLI | MCP | All enabled packs, scoped by task | No writes | `E:\npm-global\codex.cmd mcp get local-rag-core` succeeds with active `CODEX_HOME`; stdio launch is verified |
| Claude Code | MCP | All enabled packs, scoped by task | No writes | Project/user config points to the verified MCP Python runtime; `kb.health`, `kb.search`, `kb.get_chunk` callable after restart |
| Gemini CLI | MCP | All enabled packs, scoped by task | No writes | User config points to the verified MCP Python runtime |
| OpenCode | MCP config | All enabled packs, scoped by task | No writes | User config points to the same verified MCP server as Codex |
| local-translator-agent | HTTP read API | `translator_pack`, `local_translator_agent_project` | Writes disabled by default | Translation prompt includes attributed terminology/context and falls back gracefully |
| Browser extension | HTTP read API plus explicit save endpoint | `browser_saved`, `translator_pack` when translating | Manual save only, token-gated | `/health`, `/search`, `/chunks/{id}` read; no auto-save |
| local-llm-pipeline | HTTP or MCP | Project packs relevant to routed task | No automatic writes | Router/planner can retrieve attributed project context |

---

## Default Query Scopes

| Task kind | Packs |
|---|---|
| local-rag-core maintenance | `local_rag_core_project`, optionally `local_rag_core_source` |
| local-llm-pipeline work | `local_llm_pipeline_project` |
| translator work | `translator_pack`, `local_translator_agent_project` |
| browser saved-page work | `browser_saved` |
| general background retrieval | all enabled packs, excluding source code unless explicitly scoped |

---

## Verification Plan

Run these checks after any important integration or configuration change:

```powershell
rag health
python scripts/run_eval.py
python scripts/ops_verify.py
ruff check .
pytest -q -m "not real_model"
```

GitHub Actions uses the fast `not real_model` lane so clean hosted runners do
not need local neural model caches. Run the full `pytest` plus strict health,
integrity, eval, and ops verification lane before a maintenance handoff on the
local machine.

`scripts/ops_verify.py` is the entrypoint smoke test. It verifies local health,
registered pack expectations, MCP read-only tool shape, in-process HTTP read
endpoints, fixed eval quality, and MCP configuration for Codex, Claude Code,
Gemini CLI, and OpenCode when the corresponding config files are readable. It
also launches the configured stdio MCP server, runs `initialize`, and verifies
`tools/list` returns only the four read-only `kb.*` tools.

---

## Non-Goals

- Do not expose MCP write tools.
- Do not auto-ingest browser pages.
- Do not ingest full source trees into general project docs.
- Do not use remote/cloud sync as a hidden write path.
- Do not require a running HTTP server for local smoke tests; in-process checks
  are enough for routine validation.
