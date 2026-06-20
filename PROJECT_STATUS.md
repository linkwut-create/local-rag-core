# PROJECT_STATUS.md

## OPS.8 Progress

| Task | Status |
|------|--------|
| Create `BACKUP_RESTORE.md` | ✅ Done |
| Define backup manifest (what to back up) | ✅ Done |
| Define exclusions (what NOT to back up) | ✅ Done |
| Document restore flow (clone → deps → data → verify) | ✅ Done |
| Document cross-machine migration steps | ✅ Done |
| Document rollback procedure | ✅ Done |
| Verify restore flow in clean directory | ✅ Done (zero12, 2026-06-17) |
| Record pack list / chunk count / query consistency pre/post restore | ✅ Done |

---

## Current Phase: Stable Maintenance — Personal Stable Release — OPS complete ✅

**Date:** 2026-06-21
**Version:** 0.4.0
**Next:** MAINT.6 verification-performance cleanup, then formal knowledge onboarding (see docs/plans/KNOWLEDGE_ONBOARDING_PLAN.md)

---

## Hardening Phase

The project has entered the **Stable Hardening** phase. See
[STABLE_HARDENING_PLAN.md](docs/plans/STABLE_HARDENING_PLAN.md) for the full
9-stage plan covering dependency reproducibility, truthful health diagnostics,
security boundary hardening, documentation convergence, full backup/restore/migration,
Git remote and artifact separation, long-term ops automation, and final stable release.

**Current stage:** HARD.8 (Final Stable Acceptance) — COMPLETE

All 8 hardening stages complete. **Next:** Formal knowledge onboarding (see docs/plans/KNOWLEDGE_ONBOARDING_PLAN.md) Periodic maintenance per HARDENING_PLAN.

---

## MAINT.1 Progress

| Task | Status |
|------|--------|
| Create stable `v0.3.8` tag | ✅ Done |
| Configure Codex CLI/Desktop MCP entry for `local-rag-core` | ✅ Done |
| Re-ingest project docs after release-readiness changes | ✅ Done |
| Fix stale chunk cleanup for symlink-resolved source paths | ✅ Done |
| Add regression coverage for resolved-path stale cleanup | ✅ Done |
| Re-ingest affected source-code index files | ✅ Done |
| Run full validation after maintenance patch | ✅ Done (86 tests, ruff clean, eval 12/12) |

---

## MAINT.2 Progress

| Task | Status |
|------|--------|
| Document AI tool entrypoint matrix and default scopes | ✅ Done |
| Define common retrieved-context format for all AI tools | ✅ Done |
| Add operational entrypoint smoke verification script | ✅ Done |
| Verify health, packs, MCP read-only tools, HTTP read endpoints, and Codex config | ✅ Done |
| Run full validation after entrypoint planning update | ✅ Done (86 tests, ruff clean, ops verify 6/6) |
| Re-ingest updated project docs and source index | ✅ Done |

---

## MAINT.3 Progress

| Task | Status |
|------|--------|
| Extend operational smoke test beyond Codex config | ✅ Done |
| Audit Claude Code project/user MCP config | ✅ Done |
| Audit Gemini CLI MCP config | ✅ Done |
| Configure and audit OpenCode local MCP entry | ✅ Done |
| Keep MCP config audit read-only and avoid printing env values | ✅ Done |
| Verify multi-entrypoint config audit | ✅ Done (`ops_verify.py` 9/9, 86 tests, ruff clean) |

---

## MAINT.4 Progress

| Task | Status |
|------|--------|
| Add real MCP stdio launch handshake to `ops_verify.py` | ✅ Done |
| Verify `initialize` + `tools/list` over configured stdio command | ✅ Done |
| Pin local AI-tool MCP configs to verified absolute Python runtime | ✅ Done |
| Preserve read-only MCP tool boundary during runtime launch check | ✅ Done |
| Add focused ops verification tests | ✅ Done |
| Verify MAINT.4 smoke checks | ✅ Done (`ops_verify.py` 10/10, 88 tests, ruff clean) |

---

## MAINT.5 Progress

| Task | Status |
|------|--------|
| Add disabled pack count to health diagnostics | ✅ Done |
| Add pack status and source-type distributions | ✅ Done |
| Add chunk source-type distribution | ✅ Done |
| Add latest pack/chunk/audit timestamps to diagnostics | ✅ Done |
| Include observability fields in `ops_verify.py` health smoke | ✅ Done |
| Add focused diagnostics and CLI health tests | ✅ Done |
| Verify MAINT.5 checks | ✅ Done (`ops_verify.py` 10/10, 90 tests, ruff clean) |

---

## MAINT.6 Progress

| Task | Status |
|------|--------|
| Fix strict health model-cache detection for `LOCAL_RAG_MODEL_CACHE` layouts | ✅ Done |
| Avoid importing heavy ML packages for dependency-only diagnostics | ✅ Done |
| Treat forced mock embedding as non-production strict fallback | ✅ Done |
| Add pytest markers for fast vs real-backend verification lanes | ✅ Done |
| Refresh stable-state docs for 22 packs / 69341 chunks | ✅ Done |
| Verify focused diagnostics and fast-lane tests | ✅ Done |
| Add eval warmup reporting to separate cold-start cost from query latency | ✅ Done |
| Configure local bare mirror remote at `D:\AIProjects\cache\local-rag-core.git` | ✅ Done |
| Keep restored checkout as ignored local recovery evidence | ✅ Done |

---

## OPS.8 Restore Verification (2026-06-17, zero12)

**环境：** Ubuntu 24.04, Python 3.12.3, clean `/tmp` directory.

**流程：**
1. 传输源码 tarball (116KB) + 备份 tarball (16MB) 到 zero12
2. 解压源码 → 创建 venv → `pip install -e .` → 安装 typer/fastapi/uvicorn
3. 恢复 `data/packs/` + `storage/registry.sqlite` + `storage/zvec/`
4. `rag health` → `rag pack list` → `rag search`

**结果：**

| 指标 | 原系统 | 恢复系统 | 一致? |
|------|--------|----------|-------|
| Registered packs | 8 | 8 | ✅ |
| Indexed chunks | 4967 | 4967 | ✅ |
| Pack 名称/类型/状态 | 8/8 | 8/8 | ✅ |
| Top-1 chunk_id (pack-lifecycle) | `636055cc9646860c` | `636055cc9646860c` | ✅ |
| Keyword score | 1.0000 | 1.0000 | ✅ |
| Embedding backend | bge-m3 | mock* | 预期差异 |
| Vector backend | zvec | simple_flat* | 预期差异 |

\* zero12 未安装 `sentence-transformers` 和 `zvec` 原生扩展，回退到 mock/simple_flat。
FTS5 关键词搜索和 chunk_id 稳定性完全一致。

**结论：** 备份-恢复流程已验证通过。pack 数量、chunk 数量、chunk_id、
关键词评分在恢复前后完全一致。语义搜索需安装对应依赖后恢复。

## OPS.6 Progress

| Task | Status |
|------|--------|
| Add source_code_index source_type to schema/CLI/retrieval | ✅ Done |
| Ingest src/local_rag_core/**/*.py as source_code_index | ✅ Done |
| Ingest tests/**/*.py as source_code_index | ✅ Done |
| Ingest pyproject.toml as source_code_index | ✅ Done |
| Verify default search excludes source_code_index | ✅ Done |
| Verify scoped search returns source_code_index | ✅ Done |
| Source-code-specific ignore patterns (storage/, data/, .local_llm_out/) | ✅ Done |
| Update OPS_PLAN.md / PROJECT_STATUS.md / CHANGELOG.md | ✅ Done |

---

## OPS.7 Progress

| Task | Status |
|------|--------|
| Fixed query set (`eval_queries.json`) | ✅ Done |
| Script runner (`scripts/run_eval.py`) | ✅ Done |
| Evaluation docs (`eval/README.md`) | ✅ Done |
| Baseline report (12/12, top-1 100%, top-3 100%, source-type 100%, 644.7 ms) | ✅ Done |
| BGE-Reranker query | ✅ Done |
| Source-code-index query | ✅ Done |
| Source-type / noise metrics | ✅ Done |
| Optional `--rerank bge` comparison | ✅ Done |
| Cross-tool consistency spot-check | ✅ Done |

---

## OPS.8 Complete — All tasks done ✅

参见上方 [OPS.8 Restore Verification](#ops8-restore-verification-2026-06-17-zero12) 获取完整恢复验证记录。

---

## OPS.3 Progress

| Task | Status |
|------|--------|
| Transition phase marker in PROJECT_STATUS.md | ✅ Done |
| Transition phase marker in OPS_PLAN.md | ✅ Done |
| Dogfood task #1: v0.3.1 changelog via `kb.search` | ✅ Done |
| Dogfood task #2: fix `--packs` scope filter | ✅ Done |
| Complete ≥3 real dogfood tasks | ✅ Done (3/3) |
| Update dogfood lessons learned | ✅ Done |

---

## OPS.2 Verification (Complete)

See [Verification Results (OPS.2 Knowledge Governance)](#verification-results-ops2-knowledge-governance) below for the full record.

---

## System Health Snapshot

| Component          | Status      |
|--------------------|-------------|
| Database (SQLite)  | OK          |
| FTS5               | OK          |
| Vector backend     | zvec        |
| Embedding backend  | bge-m3      |
| Reranker backend   | bge-reranker   |
| Model source       | auto        |
| ModelScope available | false     |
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
- MCP server via low-level `mcp` SDK (tools registered: kb.health, kb.list_packs, kb.search, kb.get_chunk; previously FastMCP, replaced due to Windows stdio stability issues)
- FastAPI HTTP server (/health, /packs, /search, /chunks)
- Token-authenticated write endpoints with filesystem root restrictions
- Re-ingestion removes stale chunks and vectors
- Security: path traversal rejection, unsafe pack ID rejection, sensitive file exclusions
- CI workflow (GitHub Actions)
- 90 tests passing, ruff clean
- Multi-entrypoint config audit for Codex, Claude Code, Gemini CLI, and
  OpenCode via `scripts/ops_verify.py`
- Real MCP stdio launch smoke test (`initialize` + `tools/list`) for the
  configured local-rag-core server command
- Health diagnostics include pack status/source-type counts, chunk source-type
  counts, disabled pack count, and latest pack/chunk/audit timestamps
- **Runtime integration:** `local-translator-agent` now queries `translator_pack` and
  `local_translator_agent_project` via the read-only HTTP API before translating,
  injecting retrieved terminology/reference translations into prompts; falls back
  silently when local-rag-core is unavailable

### What Is Mock/Fallback
- **Embedding**: ✅ Real bge-m3, mock available via `LOCAL_RAG_EMBEDDING_BACKEND=mock`
- **Reranker**: ✅ Real BGE-Reranker (via sentence-transformers CrossEncoder), mock fallback available
- **Vector store**: Falls back to SimpleFlatVectorStore if Zvec binary extension missing

### What Is Not Yet Done
- Large-scale pack distribution
- Multi-user access control
- See **docs/plans/REMAINING_WORK_PLAN.md** for full gap map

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
SYS.4A preflight confirmed configuration and test infrastructure. SYS.4B below
verified real semantic quality.

---

## Verification Results (SYS.4B bge-m3 Semantic Quality)

| Check                              | Result          |
|------------------------------------|-----------------|
| bge-m3 model downloaded + loaded   | ✅ Verified     |
| First query embedding (cached)     | <0.2s           |
| Batch 5 doc embeddings             | 0.2s            |
| Vector dimension                   | 1024            |
| Semantic match accuracy            | ✅ Correct      |
| Keyword vs semantic on NL query    | ✅ Semantic wins |

### Model Info
- **Model**: BAAI/bge-m3 (~2.2 GB)
- **Cache**: `E:\AI\huggingface\hub\models--BAAI--bge-m3`
- **First download**: ~42 min
- **Cached load**: ~6-8s (weights only)

### Semantic vs Keyword: Decisive Test

Query: "why should AI tools not be allowed to write to the knowledge base"

| Mode    | Result                                    |
|---------|-------------------------------------------|
| Keyword | **No results found**                      |
| Hybrid  | ✅ "LLMs should not be able to modify..." (semantic=0.5551) |
| Hybrid  | ✅ "Does not auto-pollute the knowledge base" (semantic=0.5556) |

Keyword search fails on natural language. Semantic search finds the correct
MCP read-only rationale and anti-pollution rules.

### Consistency Check
Query: "pack enable disable lifecycle"

| Doc | Content                              | Similarity |
|-----|--------------------------------------|------------|
| [0] | local-rag-core general description   | 0.3757     |
| [1] | private_kb vs packs separation       | 0.5147     |
| [2] | Keyword search uses FTS5             | 0.3145     |
| [3] | Pack lifecycle enable/disable        | **0.8455** ← BEST |
| [4] | MCP tools read-only safety           | 0.4251     |

Real semantic understanding: the lifecycle query strongly matches the lifecycle
document, distinguishing it from tangentially related content.

---

## Verification Results (SYS.5 BGE-Reranker)

| Check                              | Result          |
|------------------------------------|-----------------|
| BGE-Reranker model loaded          | ✅ Verified     |
| Backend: sentence-transformers CrossEncoder | ✅       |
| Rerank 5 candidates                | ~0.5s (cached)  |
| Cross-encoder scores real          | ✅ Continuous   |
| rerank_score populated             | ✅ All set      |
| Reordering verified                | ✅ Most relevant ranked first |

### Reranker Performance

| Metric              | Value |
|---------------------|-------|
| Model               | BAAI/bge-reranker-large |
| First download      | ~40 min |
| Cached load         | ~8-10s |
| Rerank (5 docs)     | ~0.5s |
| Rerank (50 docs)    | est. ~5s |

### Refactoring Note
Switched from FlagEmbedding.FlagReranker to sentence_transformers.CrossEncoder.
CrossEncoder is bundled with sentence-transformers (already installed for bge-m3),
eliminating the FlagEmbedding dependency and transformers compatibility issues.

### Health
```
Reranker backend: bge-reranker  (was: mock)
```

---

## Verification Results (SYS.6 Pack Lifecycle)

| Check                              | Result          |
|------------------------------------|-----------------|
| Pack build from source             | ✅ Verified     |
| Pack export to .tar.gz             | ✅ Verified     |
| Pack import from .tar.gz           | ✅ Verified     |
| chunk_id stable across round-trip  | ✅ Identical    |
| Score stable across round-trip     | ✅ 9.0107 → 9.0107 |
| Manifest preserved                 | ✅ Full JSON    |
| Other packs unaffected             | ✅ No contamination |
| Source type correct                | ✅ pack         |

### Export Archive Contents
```
sys6_pack.tar.gz
├── manifest.json       (pack metadata, embedding model, chunker version)
├── chunks.sqlite       (SQLite chunk database)
├── index.zvec/         (full Zvec native index)
└── sources/            (original source documents)
```

### Chunk ID Stability Proof
```
Before export:  sys6_pack:7eb4aec9b292c901  Score: 9.0107
After import:   sys6_pack:7eb4aec9b292c901  Score: 9.0107
→ Identical! Chunk IDs are content-hash stable.
```

### Cross-Contamination Check
```
Query "local knowledge library" after sys6_pack import:
  → Returns docs_test_pack results only (correct, no leakage)
```

---

## Verification Results (SYS.7 MCP/HTTP Interface)

| Check                              | Result          |
|------------------------------------|-----------------|
| MCP tools registered               | 4              |
| MCP read-only enforcement          | 0 write tools  |
| kb.health                          | OK             |
| kb.list_packs                      | OK             |
| kb.search (with attribution)       | OK             |
| kb.get_chunk                       | OK             |
| HTTP GET /health                   | 200            |
| HTTP GET /packs                    | 200            |
| HTTP POST /search                  | 200            |
| HTTP GET /chunks/{id}              | 200            |
| Write endpoint auth gate           | 6/6 gated      |

### MCP Tools (Read-Only)
```
kb.health        — database health + counts
kb.list_packs    — registered packs with metadata
kb.search        — keyword/semantic/hybrid search with attribution
kb.get_chunk     — full chunk content by ID
```
No write tools exposed: no ingest, delete, reindex, write_file, or
download_pack tools registered in the MCP interface.

### HTTP API
Read-only (no auth):
- GET /health — system health + diagnostics
- GET /packs — list registered packs
- POST /search — search across knowledge base
- GET /chunks/{chunk_id} — retrieve chunk content

Write (token-gated):
- POST /packs/{id}/enable, /disable, /build, /export, /import
- POST /project/ingest

---

## Verification Results (WORK.1 Claude Code Integration)

| Check                              | Result          |
|------------------------------------|-----------------|
| MCP server config added            | ✅ ~/.claude/mcp.json |
| 4 MCP tools operational            | ✅ Verified     |
| kb.health → status OK              | ✅ 2 packs, 37 chunks |
| kb.list_packs → 2 packs            | ✅ Full metadata |
| kb.search → attributed results     | ✅ chunk_id/source/pack/score |
| kb.get_chunk → content retrieved   | ✅ Full text    |
| Zero write tools in MCP            | ✅ Read-only    |
| CLAUDE.md workflow created         | ✅ Pre-modification query flow |

### Claude Code MCP Configuration
```json
"local-rag-core": {
    "command": "python",
    "args": ["-m", "local_rag_core.interfaces.mcp_server"],
    "cwd": "C:\\Users\\Zero\\local-rag-core"
}
```
Added to `~/.claude/mcp.json`. Takes effect on next Claude Code restart.

### Pre-Modification Workflow (CLAUDE.md)
Claude Code must query local-rag-core before modifying code:
1. `kb.health` + `kb.list_packs` — system state
2. `kb.search "<topic>"` — relevant decisions and constraints
3. Summarize retrieved context
4. Propose changes with attribution

---

## Verification Results (WORK.2 Multi-Tool Integration)

| Tool        | Config File              | Status      |
|-------------|--------------------------|-------------|
| Claude Code | ~/.claude/mcp.json       | Configured  |
| Codex       | ~/.codex/config.toml     | Configured  |
| Gemini CLI  | ~/.gemini/settings.json  | Configured  |
| OpenCode    | (same as Codex config)   | Available   |

### Multi-Tool Consistency Guarantee
- All tools query the same SQLite + Zvec backend
- Chunk IDs are content-hash stable → identical results across tools
- Pack enable/disable state is shared → consistent scoping
- MCP is read-only for all tools → no cross-contamination

### MCP_INTEGRATION.md
Created comprehensive integration guide covering all three tools with
configuration snippets, tool descriptions, and HTTP API fallback.

---

## Verification Results (WORK.3 Project Knowledge Population)

| Check                              | Result          |
|------------------------------------|-----------------|
| Docs ingested                      | 6 files + docs/ |
| Chunks indexed                     | 118            |
| Source type                        | private_project |
| Total packs                        | 3              |
| Total chunks                       | 155            |
| Q&A: project phase                 | ✅ Hits        |
| Q&A: MCP tools + read-only         | ✅ Hits        |
| Q&A: pack build/export/import      | ✅ Hits        |
| --no-private excludes project docs | ✅ Verified    |

### Ingested Documents
```
README.md             → 38 chunks
CLAUDE.md             →  5 chunks
PROJECT_STATUS.md     → 43 chunks
CHANGELOG.md          → 10 chunks
MCP_INTEGRATION.md    →  8 chunks
docs/plans/*.md       → 14 chunks
Total: 118 chunks (private_project)
```

### Isolation Verification
```
"current phase of the project" WITH private:
  → PROJECT_STATUS.md (private_project) ✅

"current phase of the project" --no-private:
  → sys6_pack + docs_test_pack (public packs only) ✅
  → Zero private_project results leaked
```

---

## Verification Results (WORK.4 Translator Integration)

| Check                              | Result          |
|------------------------------------|-----------------|
| Translator pack created            | ✅ 4 docs      |
| Terminology (tech)                 | ✅ 9 terms     |
| Terminology (Nishida philosophy)   | ✅ 8 terms     |
| Translation profiles               | ✅ 3 profiles  |
| Translation history                | ✅ 4 entries   |
| Chunks indexed                     | 11             |
| Total packs / chunks               | 4 / 166        |
| Tech term retrieval                | ✅ Hits        |
| Nishida term retrieval             | ✅ Hits        |
| Profile-specific retrieval         | ✅ Hits        |
| Historical translation recall      | ✅ Hits        |

### Translator Pack Contents
```
translator_pack/
├── terminology_tech.md       (AI/ML + software terms, JA/ZH/EN)
├── nishida_terms.md          (Nishida Kitaro philosophy glossary)
├── translation_profile.md    (tech-docs, philosophy, general profiles)
└── translation_history.md    (sample query → translation → correction log)
```

### Profile Structure
```
tech-docs:   EN/JA → ZH, keep acronyms, formal tone
philosophy:  JA → ZH/EN, preserve kanji, add translator notes
general:     any → ZH, natural tone, localize idioms
```

---

## Verification Results (WORK.5 Browser Extension)

| Check                              | Result          |
|------------------------------------|-----------------|
| Browser pack created               | ✅ 3 pages     |
| Chunks indexed                     | 10             |
| Total packs / chunks               | 5 / 176        |
| Pre-summarization retrieval        | ✅ Hits        |
| Cross-article retrieval            | ✅ Hits        |
| BROWSER_INTEGRATION.md             | ✅ Created     |
| Temporary vs permanent distinction | ✅ Documented   |
| Sensitive domain filtering         | ✅ Documented   |

### Browser Pack Contents
```
browser_saved/ (10 chunks)
├── page_rag_explained.md       (RAG intro, how it works, key components)
├── page_zvec_intro.md          (Zvec features, local-rag-core usage)
└── page_transformer_terms.md   (cross-encoder, bi-encoder, key terms)
```

### HTTP API Flow
```
Before reading a page:
  POST /search → retrieve related saved content → inform reading

User explicitly saves a page:
  Extract content → POST /packs/build → indexed in browser_saved

Security:
  - No auto-save (user must trigger)
  - Sensitive domain blocklist
  - Token auth for writes
  - 127.0.0.1 only (no network exposure)
```

### Integration Guide
Created BROWSER_INTEGRATION.md with:
- API endpoint reference
- Integration flow diagram
- JavaScript configuration snippet
- Security rules and domain filtering
- Server startup instructions

---

## Verification Results (OPS.1 Runtime Acceptance)

| Check                              | Result          |
|------------------------------------|-----------------|
| pytest                             | 71 passed       |
| ruff                               | All clear       |
| rag health                         | OK (5 packs / 176 chunks) |
| MCP tool count                     | 4               |
| MCP read-only enforcement          | 0 write tools   |
| CLI pack list                      | 5 packs listed  |
| CLI hybrid search (phase query)    | 3 results       |
| CLI hybrid search (lifecycle query)| 3 results       |
| CLI hybrid search (MCP tools query)| 3 results       |
| CLI chunk get                      | Full content + metadata |
| Claude Code MCP config             | ✅ Verified     |
| Codex MCP config                   | ✅ Verified     |
| Gemini CLI MCP config              | ✅ Configured (not used in workflow) |

### MCP Tools Exposed (Read-Only)

Verified by inspecting `src/local_rag_core/interfaces/mcp_server.py` and by
programmatically calling `list_tools()`:

```
kb.health      — database health + counts
kb.list_packs  — registered packs with metadata
kb.search      — keyword/semantic/hybrid search with attribution
kb.get_chunk   — full chunk content by ID
```

No write tools are exposed. Tool names do not contain: `ingest`, `import`,
`export`, `delete`, `remove`, `reindex`, `write`, `download`, or `project`.

### Runtime Verification Method

Direct MCP tool invocation from this Claude Code session was interrupted by the
harness (no permission popup visible to the user). To avoid unreliable
session-level MCP calls, runtime acceptance was performed via the equivalent CLI
path, which exercises the same SQLite + Zvec backend and the same
`RetrieverService` / `PackManager` code:

```bash
rag pack list
rag search -m hybrid -l 3 "current phase of local-rag-core"
rag search -m hybrid -l 3 "pack lifecycle export import chunk id stable"
rag search -m hybrid -l 3 "which MCP tools are exposed and why are they read only"
rag chunk get local_rag_core_project:636055cc9646860c
```

All commands returned attributed results with `chunk_id`, `pack_id`,
`source_type`, `source_path`, and `score` / `semantic` / `keyword` scores.

### Sample Search Result

**Query:** `pack lifecycle export import chunk id stable`

| Field        | Value                                                |
|--------------|------------------------------------------------------|
| chunk_id     | `local_rag_core_project:636055cc9646860c`           |
| pack_id      | `local_rag_core_project`                             |
| source_type  | `private_project`                                    |
| source_path  | `C:\Users\Zero\local-rag-core\PROJECT_STATUS.md`     |
| title        | `Chunk ID Stability Proof`                           |
| score        | `0.8339`                                             |
| semantic     | `0.6199`                                             |
| keyword      | `1.0000`                                             |

### Multi-Tool Configuration

All three target tools are configured to start the same MCP server:

```
command: python
args:    ["-m", "local_rag_core.interfaces.mcp_server"]
cwd:     C:\Users\Zero\local-rag-core
```

- **Claude Code** (`~/.claude/mcp.json`): ✅ configured
- **Codex** (`~/.codex/config.toml`): ✅ configured
- **Gemini CLI** (`~/.gemini/settings.json`): ✅ configured, but user confirmed
  Gemini CLI is not part of the active workflow, so runtime invocation was not
  required.

The configured `cwd` is a symlink:

```
C:\Users\Zero\local-rag-core -> /d/AIProjects/projects/local-rag-core
```

This resolves to the actual repository, so all three tools point to the same
backend state.

### Known Issues

- CLI output on Windows may hit a `gbk` codec error when printing Unicode
  characters such as `✅` (U+2705). The search itself succeeds and returns
  results; the failure is in terminal rendering. This is cosmetic and does not
  affect MCP/HTTP runtime.

---

## Verification Results (OPS.2 Knowledge Governance)

| Check                              | Result          |
|------------------------------------|-----------------|
| `KNOWLEDGE_GOVERNANCE.md` created  | ✅ Done         |
| README.md governance section       | ✅ Done         |
| README.md MCP implementation note  | ✅ Done         |
| `local-llm-pipeline` docs ingested | ✅ 1860 chunks  |
| `local-translator-agent` docs ingested | ✅ 1024 chunks |
| Post-ingestion `rag health`        | ✅ 7 packs / 4920 chunks |
| Pack list shows new private_project packs | ✅ |
| Eval query: project phase          | ✅ local_rag_core_project in top-3 |
| Eval query: pack lifecycle         | ✅ local_rag_core_project top-3 |
| Eval query: MCP tools read-only    | ✅ local_rag_core_project + docs_test_pack in top-3 |
| Cross-project retrieval: pipeline architecture | ✅ local_llm_pipeline_project top-3 |
| Cross-project retrieval: translator memory design | ✅ local_translator_agent_project top-3 |
| `rag chunk get` on new pack        | ✅ Full content + metadata |
| pytest                             | 71 passed       |
| ruff                               | All clear       |

### Ingested Private Project Packs

| Pack ID | Files | Chunks | Source Type |
|---------|------:|-------:|-------------|
| `local_llm_pipeline_project` | 132 markdown files | 1860 | `private_project` |
| `local_translator_agent_project` | 79 markdown files | 1024 | `private_project` |

Ingestion was limited to `.md` files only; source code, binaries, `.env`,
`.venv`, `.git`, and build artifacts were excluded per `KNOWLEDGE_GOVERNANCE.md`.
Batches were kept under the vector store's 1024-chunk write limit.

---

## OPS.3 Dogfood Tasks

### Dogfood #1: v0.3.1 Changelog via `kb.search`

**Goal:** Use retrieved project context to write the OPS.2 completion changelog.

**Retrieval:**
- `rag search "OPS.2 knowledge governance scope packs ingestion"` → top results
  from `KNOWLEDGE_GOVERNANCE.md`, `README.md`, and `OPS_PLAN.md`.
- `rag search "local-llm-pipeline local-translator-agent ingestion counts"` →
  confirmed 1,860 and 1,024 chunks.

**Outcome:** CHANGELOG.md `0.3.1` entry written with accurate counts, pack IDs,
and verification results. Retrieval avoided re-reading all staging scripts.

**Effectiveness:** High — the search returned the exact governance doc and
ingestion stats needed.

### Dogfood #2: Fix `--packs` Scope Filter

**Goal:** Investigate why `rag search "..." --packs local_rag_core_project` was
returning results from `local_translator_agent_project`.

**Retrieval:**
- `rag search "scope_packs RetrieverService filter" --packs local_rag_core_project`
  returned the relevant `docs/plans/2026-06-14-query-routing-pack-selection.md`
  chunk, confirming where `scope_packs` is threaded.
- Read `src/local_rag_core/retrieve/hybrid.py`, `semantic.py`, `db/fts.py`, and
  `interfaces/cli.py` to trace the filter logic.

**Root cause:** `scope_private=True` (the default) was expanding the search to
all `private` and `private_project` packs whenever an explicit `scope_packs` list
was supplied. This made `--packs <one_project>` behave like "this project plus
all other private projects" instead of "only this project (plus user private
notes)".

**Fix:**
- `src/local_rag_core/db/fts.py`: When `scope_packs` is explicit, only include
  user private notes (`source_type='private'`) automatically; unlisted
  `private_project` packs are excluded. Blanket private exclusion now only
  applies when no explicit scope is given.
- `src/local_rag_core/retrieve/semantic.py`: Same narrowing for vector search
  candidate resolution and SQL post-filtering.
- `tests/test_hybrid_search.py`: Added
  `test_explicit_scope_excludes_unlisted_private_project` covering semantic,
  keyword, and `--no-private` explicit-pack cases.

**Verification:**
- `pytest` → 72 passed (was 71).
- `ruff check .` → clean.
- `rag search "MCP tools read only" --packs local_rag_core_project` → returns
  only `local_rag_core_project` chunks.
- `rag search "MCP tools read only" --packs local_rag_core_project --no-private`
  → still returns the listed project, excluding user private notes.

**Effectiveness:** High — the bug was found by dogfooding the CLI scope flag
and fixed without breaking existing `--no-private` behavior.

### Dogfood #3: Fixed Eval Query Set + Retrieval Quality Regression Runner

**Goal:** Establish a repeatable retrieval evaluation so future changes can
measure whether local-rag-core is getting better or worse.

**Retrieval:**
- `rag search "local-rag-core retrieval quality eval queries"` → located
  OPS.7 notes in `OPS_PLAN.md` and `README.md`.
- `rag search "RetrieverService query router scope_packs"` → confirmed that
  `src/local_rag_core/retrieve/hybrid.py` auto-routes unscoped queries to a
  subset of `pack` source_type packs, silently excluding `private_project`
  content from default searches.

**Root cause:** `QueryRouter.route_query` only considers packs where
`source_type = 'pack'`. When a user runs an unscoped search, the service
replaced `scope_packs=None` with the router's pack list, which meant
`private_project` documentation (including the project's own docs and the
newly-ingested pipeline/translator docs) was dropped from the candidate pool.
This explained why eval queries kept returning `docs_test_pack`,
`translator_pack`, and `browser_saved` instead of project docs.

**Fix:**
- `src/local_rag_core/retrieve/hybrid.py`: removed the automatic query-router
  override for unscoped searches. Default hybrid/semantic/keyword searches now
  query all enabled packs, respecting `scope_private` / `scope_packs` exactly as
  the user (or CLI) specified.
- `QueryRouter` is kept in the codebase for future opt-in routing but is no
  longer silently applied.

**Eval artifacts:**
- `eval_queries.json`: 10 fixed queries covering project status, MCP read-only
  rationale, pack lifecycle, embedding backend, pipeline architecture,
  translator memory design, translation terms, browser-saved content, scoped
  search, and knowledge governance.
- `scripts/run_eval.py`: loads the query set, runs each query through
  `RetrieverService`, checks top-1 pack and top-3 recall, records latency, and
  writes a JSON report. Supports `--exclude-packs` to keep temporary test packs
  out of the quality measurement.

**Baseline (after fixes, excluding `docs_test_pack` and `sys6_pack`):**
| Metric | Value |
|--------|-------|
| Total queries | 10 |
| Top-1 accuracy | 100% |
| Top-3 recall | 100% |
| Avg latency | ~718 ms |

**Verification:**
- `pytest` → 72 passed.
- `ruff check .` → clean.
- `PYTHONIOENCODING=utf-8 python scripts/run_eval.py` → 10/10 pass.

**Effectiveness:** Very high — building the eval immediately exposed a silent
routing bug that was degrading cross-project retrieval. Fixing it raised
baseline top-1 accuracy from 30% to 100%.

---

## Architecture Notes

- **private_kb**: User's long-term private notes (source_type=private)
- **packs**: Modular, shareable documentation packages (source_type=pack)
- **private_project**: Local source code repositories with filters
- All chunks carry source_type, pack_id/project_id, chunk_id, and score
- MCP interface is strictly read-only (no ingest/delete/reindex/write tools)
- Embedding model loading is offline-only by default (ALLOW_MODEL_DOWNLOAD=false)

---

## Project Complete — OPS Phase Concluded

All 8 OPS phases (OPS.0–OPS.8) are complete. The knowledge base is backupable,
restorable, and cross-machine migratable.

See **docs/plans/REMAINING_WORK_PLAN.md** for remaining work items across
12 categories beyond the OPS phase.

See **OPS_PLAN.md** for the full OPS phase roadmap and verification records.


## Final Stable Release (2026-06-20)

- **Version:** 0.4.0
- **Tag:** v0.4.0-personal-stable
- **Tests:** 105 passed
- **Backends:** bge-m3 + Zvec + BGE-Reranker (all real)
- **Strict readiness:** True
- **Integrity:** 7/7 OK
- **Current packs:** 22 registered (20 enabled, 2 disabled)
- **Current chunks:** 69341
- **Backup:** exports/personal-backups/
- **External bundle:** D:/AIProjects/cache/local-rag-core-20260620.bundle
- **Git mirror remote:** D:/AIProjects/cache/local-rag-core.git
- **Path audit:** All paths normalized to D:/AIProjects
- **Next phase:** Formal knowledge onboarding
