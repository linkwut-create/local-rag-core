# PROJECT_STATUS.md

## Current Phase: SYS.4A — Embedding Preflight Complete

**Date:** 2026-06-15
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
- Real bge-m3 semantic quality verification (SYS.4B)
- Real BGE-Reranker integration (SYS.5)
- MCP/HTTP interface standalone smoke test (SYS.7)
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

## Verification Results (SYS.2 CLI Closed-Loop)

| Check                       | Result        |
|-----------------------------|---------------|
| pytest                      | 66 passed     |
| ruff                        | All clear     |
| rag health                  | Stable output |
| docs_test_pack ingest       | 33 chunks     |
| Keyword search (3 queries)  | All returned  |
| Hybrid search (2 queries)   | All returned  |
| chunk get                   | Full content  |
| Disable → search exclusion  | Confirmed     |
| Enable → search restoration | Confirmed     |
| Attribution fields present  | All verified  |
| .gitignore coverage         | Clean         |
| git status                  | Clean         |

### CLI Closed-Loop Log
```
rag ingest tmp_sys2_docs --pack docs_test_pack → 33 chunks

Keyword searches:
  "private_kb and packs separation"  → 3 results
  "pack enable disable lifecycle"    → 3 results
  "mock embedding fallback status"   → 2 results

Hybrid searches:
  "how does the system separate..."  → 3 results
  "why should MCP tools stay read..." → 3 results

rag chunk get docs_test_pack:b89628bb5ad9c032 → Full content + metadata

rag pack disable docs_test_pack → No results found
rag pack enable docs_test_pack  → 3 results restored (same chunk_ids)
```

### Attribution Verification
Every search result carries:
- ✅ `chunk_id` (e.g. `docs_test_pack:b89628bb5ad9c032`)
- ✅ `source_type` (e.g. `pack`)
- ✅ `pack_id` (e.g. `docs_test_pack`)
- ✅ `score` (e.g. `5.2531` for keyword, `0.3527` for hybrid)
- ✅ `title`, `section`, `source_path`, `text_snippet`

### Pack Lifecycle Verified
| State            | Search Result           |
|------------------|------------------------|
| After ingest     | ✅ Returns chunks      |
| After disable    | ✅ No results          |
| After enable     | ✅ Results restored    |

### Q&A Retrieval Check
| Question                                                     | Top Result Source              |
|--------------------------------------------------------------|--------------------------------|
| How does system separate private_kb and packs?               | architecture.md: Why Separation Matters |
| Why should MCP tools stay read-only?                         | safety.md: Rationale           |
| What is the pack enable/disable lifecycle?                   | pack_lifecycle.md: Key Behaviors |

---

## Verification Results (SYS.3 Zvec Persistence)

| Check                            | Result        |
|----------------------------------|---------------|
| Zvec index files on disk         | ✅ Verified   |
| Index structure (segments, manifest, idmap) | ✅ Native Zvec |
| NOT JSON fallback                | ✅ Confirmed  |
| Collection open after restart    | ✅ Verified   |
| Query returns results with scores| ✅ Verified   |
| Vector backend health            | zvec          |

### Zvec Index Structure
```
storage/zvec/docs_test_pack/
├── 0/           (segment data — 2 files)
├── 1/           (segment data)
├── del.0        (deletion log — 72 bytes)
├── idmap.0/     (ID mapping — 14 files)
├── LOCK         (lock file)
└── manifest.3   (manifest — 210 bytes)
```

### Persistence Verification
A standalone Python script (fresh process, no shared state) successfully:
1. Opened the collection via `zvec.open(path=...)`
2. Queried with a mock embedding vector
3. Returned ranked results with scores

This confirms the index survives process restart — Zvec is the real vector backend, not SimpleFlatVectorStore.

---

## Verification Results (SYS.4A Embedding Preflight)

| Check                                | Result        |
|--------------------------------------|---------------|
| Embedding backend config env var     | ✅ Added      |
| `LOCAL_RAG_EMBEDDING_BACKEND`        | mock/bge-m3/auto |
| `LOCAL_RAG_MODEL_CACHE`              | ✅ Added      |
| `BgeM3Embedder` respects config      | ✅ Verified   |
| `get_system_status` reports clearly  | ✅ Verified   |
| Health output labels backend         | ✅ Clear       |
| 5 new preflight tests (no download)  | ✅ 5 passed   |
| Full test suite                      | ✅ 71 passed  |
| README.md embedding section          | ✅ Added      |

### Embedding Backend Modes
```
LOCAL_RAG_EMBEDDING_BACKEND=mock   → force mock (structural testing)
LOCAL_RAG_EMBEDDING_BACKEND=bge-m3 → force real model
LOCAL_RAG_EMBEDDING_BACKEND=auto   → auto-detect (default)
```

### Required Install for Real Embedding
```bash
pip install -e ".[embedding]"     # installs sentence-transformers
ALLOW_MODEL_DOWNLOAD=true         # allow first model pull (offline by default)
```

### Model Cache
- Default: `~/.cache/huggingface/hub/`
- Override: `LOCAL_RAG_MODEL_CACHE=/path/to/cache`

### Note
Real bge-m3 semantic quality is NOT yet verified — this preflight only
confirms the configuration, fallback, and test infrastructure are ready.
Quality verification is deferred to SYS.4B.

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

**SYS.4B**: bge-m3 Small-Scale Verification
- Load bge-m3 from local cache (or download with ALLOW_MODEL_DOWNLOAD=true)
- Re-ingest a small test document set with real embeddings
- Run semantic search and compare against keyword search results
- Record speed, memory, and first-load time
