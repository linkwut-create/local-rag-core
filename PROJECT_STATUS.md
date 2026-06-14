# PROJECT_STATUS.md

## Current Phase: SYS.1 — Baseline Frozen

**Date:** 2026-06-14
**Version:** 0.2.0

---

## System Health Snapshot

| Component          | Status      |
|--------------------|-------------|
| Database (SQLite)  | OK          |
| FTS5               | OK          |
| Vector backend     | zvec        |
| Embedding backend  | mock        |
| Reranker backend   | mock        |
| MCP dependency     | available   |
| API dependency     | available   |

---

## Capability Boundaries

### What Works (Real)
- SQLite registry (packs, chunks, audit log)
- FTS5 keyword search (BM25)
- Pack registration, enable, disable
- CLI: `rag health`, `rag pack list`, `rag ingest`, `rag search`, `rag chunk get`, `rag pack enable/disable`
- Pack build, export, import (with security validations)
- Project ingestion with exclusions
- Mock embedding (deterministic word-overlap hash)
- Zvec as vector backend (dependency available, used in tests)
- FastMCP server (tools registered: kb.health, kb.list_packs, kb.search, kb.get_chunk)
- FastAPI HTTP server (/health, /packs, /search, /chunks)
- Token-authenticated write endpoints with filesystem root restrictions
- Re-ingestion removes stale chunks and vectors
- Security: path traversal rejection, unsafe pack ID rejection, sensitive file exclusions
- CI workflow (GitHub Actions)
- 66 tests passing, ruff clean

### What Is Mock/Fallback
- **Embedding**: Mock word-overlap hash (bge-m3 real model available but not yet loaded)
- **Reranker**: Mock word-overlap heuristic (BGE-Reranker available but not yet loaded)
- **Vector store**: Falls back to SimpleFlatVectorStore if Zvec binary extension missing

### What Is Not Yet Done
- Real bge-m3 embedding integration
- Real BGE-Reranker integration
- Zvec persistent index verification (restart + reload)
- Pack lifecycle full verification (manifest round-trip)
- MCP/HTTP interface standalone smoke test
- Real project knowledge base population
- External agent integration (Claude Code, Gemini CLI, etc.)

---

## Verification Results (SYS.1 Baseline)

| Check                  | Result        |
|------------------------|---------------|
| pytest                 | 66 passed     |
| ruff                   | All clear     |
| rag health             | Stable output |
| CLI smoke test         | Passed        |
| .gitignore coverage    | Clean         |
| git status             | Clean         |

### CLI Smoke Test Log
```
rag health               → Database: OK, FTS5: OK, embedding: mock, vector: zvec, reranker: mock
rag pack list            → No packs registered yet.
rag ingest README.md     → 32 chunks indexed
rag search keyword       → 3 results with source_type/pack_id/chunk_id/score
rag search hybrid        → 3 results with semantic + keyword scores
rag chunk get            → Full content returned
rag pack disable         → Search returns no results
rag pack enable          → Search returns results again
```

---

## Architecture Notes

- **private_kb**: User's long-term private notes (source_type=private)
- **packs**: Modular, shareable documentation packages (source_type=pack)
- **private_project**: Local source code repositories with filters
- All chunks carry source_type, pack_id/project_id, chunk_id, and score
- MCP interface is strictly read-only (no ingest/delete/reindex/write tools)
- Embedding model loading is offline-only by default (ALLOW_MODEL_DOWNLOAD=false)

---

## Next Phase

**SYS.2**: CLI Internal Closed-Loop Verification
- Create docs_test_pack with 3-5 markdown documents
- Full ingest → search → chunk_get → disable → enable cycle
- Verification via Q&A retrieval
