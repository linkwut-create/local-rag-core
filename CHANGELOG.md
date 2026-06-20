# Changelog

## Unreleased — 2026-06-21 (Maintenance: Health Diagnostics and Fast Test Lane)

- Fixed strict health diagnostics to detect HuggingFace model caches under the
  same layouts used by the model resolver, including
  `LOCAL_RAG_MODEL_CACHE\hub`.
- Replaced heavy dependency imports in health diagnostics with lightweight
  module-spec checks.
- Tightened strict readiness semantics so a forced mock embedding backend is
  reported as a fallback, not production-ready.
- Added pytest markers for `real_model` / `slow` and defaulted ordinary tests
  to the deterministic mock embedding backend.
- Added eval warmup reporting so cold-start model loading is visible but not
  mixed into steady-state query latency.
- Configured a local bare mirror remote at
  `D:\AIProjects\cache\local-rag-core.git` for Git history recovery.
- Ignored the restored checkout directory while keeping it available as local
  recovery evidence.
- Refreshed stable-state documentation for the current 22-pack / 69341-chunk
  knowledge base.

## 0.4.0-personal-stable — 2026-06-20 (Stable Hardening Complete)

All 8 HARD stages complete. Project enters long-term stable maintenance.

- HARD.0: Baseline audit (12 defects documented)
- HARD.1: Dependency CI reproducibility (fix mcp extra, add all extra, test skip markers)
- HARD.2: Truthful health diagnostics (fix MCP detection, per-backend diag, strict_ready)
- HARD.3: Security boundary hardening (exact MCP tool set test, 6-endpoint auth gating)
- HARD.4: UTC timezone-aware timestamps + documentation convergence
- HARD.5: Integrity checks (rag integrity), schema versioning
- HARD.6: Git bundle for off-machine backup
- HARD.7+8: Final stable acceptance and v0.4.0-personal-stable tag

Verification: 95 tests pass, ruff clean, integrity OK, all backends real.
See docs/plans/STABLE_HARDENING_PLAN.md for full details.


## 0.3.13 — 2026-06-19 (Health Observability)

- Expanded `get_system_status()` and `rag health` with operational diagnostics:
  disabled pack count, pack status counts, pack source-type counts, chunk
  source-type counts, latest pack update, latest chunk timestamp, and latest
  audit action/target/time.
- Updated `scripts/ops_verify.py` to require the new observability fields in
  its health smoke check.
- Added focused diagnostics tests covering source-type/status distributions,
  latest audit metadata, and CLI health output.
- Validation: `scripts/ops_verify.py` passes all 10 checks including the new
  health fields and fixed eval; `ruff check .` is clean; 90 tests pass.

## 0.3.12 — 2026-06-19 (MCP Stdio Runtime Handshake)

- Added an `mcp_stdio_launch` check to `scripts/ops_verify.py`. The smoke test
  now starts the configured MCP server over stdio, runs `initialize`, then runs
  `tools/list` to verify the real client launch path exposes only the four
  read-only `kb.*` tools.
- Fixed local AI-tool MCP configs to use the verified absolute Python runtime
  `C:\Users\Zero\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe`
  instead of relying on `python` PATH resolution.
- Matched the current low-level MCP SDK transport behavior by using
  newline-delimited JSON-RPC in the smoke test.
- Added focused tests for absolute `python.exe` config validation and the
  newline-delimited MCP request encoder.
- Validation: `scripts/ops_verify.py` passes all 10 checks including stdio
  launch and fixed eval; `ruff check .` is clean; 88 tests pass.

## 0.3.11 — 2026-06-18 (Multi-Entrypoint Config Audit)

- Extended `scripts/ops_verify.py` from Codex-only config checking to
  multi-entrypoint MCP config auditing for Codex, Claude Code, Gemini CLI, and
  OpenCode.
- Added JSON/BOM-safe config parsing for Claude/Gemini/OpenCode MCP settings
  without printing environment values from user config files.
- Configured the local OpenCode user profile with the `local-rag-core` MCP
  server entry pointing at `python -m local_rag_core.interfaces.mcp_server`.
- Validation: `scripts/ops_verify.py` passes all 9 checks including fixed eval,
  Codex config, Claude config, Gemini config, and OpenCode config;
  `ruff check .` is clean, and 86 tests pass.

## 0.3.10 — 2026-06-18 (AI Entrypoint Operations Plan)

- Added `docs/AI_TOOL_ENTRYPOINTS.md`, defining the personal-use integration
  plan for Codex, Claude Code, Gemini CLI, OpenCode, translator workflows,
  browser workflows, and local LLM pipelines.
- Standardized the retrieved-context format expected across AI entrypoints:
  `chunk_id`, `pack_id`, `source_type`, `source_path`, score, and excerpt.
- Added `scripts/ops_verify.py`, an operational smoke checker for system health,
  expected packs, MCP read-only tool shape, in-process HTTP read endpoints,
  Codex config, and fixed retrieval eval.
- Re-ingested the entrypoint plan, updated project docs, and ops verification
  script into `local_rag_core_project` / `local_rag_core_source`.
- Validation: `scripts/ops_verify.py` passes all 6 checks including fixed eval,
  `ruff check .` is clean, and 86 tests pass.

## 0.3.9 — 2026-06-18 (Maintenance: Source Path Cleanup)

- Fixed stale chunk cleanup when an existing `source_path` and the current
  ingest target refer to the same real file through different path strings
  (for example `C:\Users\Zero\local-rag-core` symlinked to
  `D:\AIProjects\projects\local-rag-core`).
- Added regression coverage proving re-ingest removes stale chunks whose stored
  path resolves to the current source file.
- Re-ingested `local_rag_core_project` documentation through the CLI lifecycle
  after the v0.3.8 release-readiness and Codex configuration updates.
- Re-ingested affected `local_rag_core_source` files
  (`src/local_rag_core/packs/manager.py`, `tests/test_ingest.py`) after the
  maintenance fix.
- Validation: 86 tests passing, `ruff check .` clean, fixed retrieval eval
  12/12 with 100% top-1/top-3/source-type accuracy.

## 0.3.8 — 2026-06-17 (ModelScope-First Model Download)

- Synced release-readiness metadata: `pyproject.toml` now reports version
  `0.3.8`, Codex CLI MCP configuration is documented with the Windows `.cmd`
  shim, and stale OPS.8 remaining-work text now reflects the completed restore
  verification.
- **Prioritize ModelScope (魔搭) for model downloads.** Added a shared model
  resolver in `src/local_rag_core/models/resolver.py` that tries ModelScope
  first and falls back to HuggingFace Hub.
- New environment variables:
  - `LOCAL_RAG_MODEL_SOURCE` (`auto`/`modelscope`/`huggingface`, default `auto`)
  - `USE_MODELSCOPE=true` shorthand for `LOCAL_RAG_MODEL_SOURCE=modelscope`
- New optional dependency group `[modelscope]` in `pyproject.toml`.
- `LOCAL_RAG_MODEL_CACHE` is now actually used by both ModelScope and
  HuggingFace loaders (previously defined but ignored).
- `BgeReranker` now correctly passes `local_files_only` to the model loader,
  so `ALLOW_MODEL_DOWNLOAD=false` is fully enforced for reranking.
- `rag health` now reports `model_source` and `modelscope_available`.
- Added `tests/test_model_resolver.py` covering source selection, ModelScope
  path, HuggingFace fallback, forced errors, and custom cache directories.
- Updated README.md and `.env.example` with ModelScope configuration.

## 0.3.7 — 2026-06-17 (OPS.7 Retrieval Quality Evaluation Set)

- **OPS.7 retrieval quality evaluation set complete.** Established a fixed
  12-query evaluation set in `eval_queries.json` covering all 8 OPS.7 questions.
- Added `eval/README.md` documenting the eval purpose, query-to-goal mapping,
  metric definitions, baseline results, and regression interpretation guide.
- Hardened `scripts/run_eval.py`:
  - Added `--rerank {none,bge}` optional comparison.
  - Records top-1 `source_type` and top-3 noise pack counts.
  - Computes `source_type_accuracy` alongside top-1/top-3 metrics.
- Added `reranker-role` query to verify BGE-Reranker rationale retrieval.
- Added `source-code-hybrid` query scoped to `local_rag_core_source` to verify
  source-code-index retrieval.
- Baseline (rerank=none): 12/12 queries pass, top-1 100%, top-3 100%,
  source-type 100%, avg latency 644.7 ms.
- Verified rerank=bge falls back to mock reranking when the model is unavailable,
  which currently degrades top-1 accuracy; default eval therefore remains
  rerank=none until the reranker model is cached.
- Full test suite: 72 passing; ruff clean.

## 0.3.6 — 2026-06-17 (OPS.6 Source Code Indexing Pre-Check)

- **OPS.6 source code indexing pre-check complete.** Added `source_code_index`
  as a first-class `source_type` alongside `private`, `pack`, and `private_project`.
- Updated database schema and migrations to support `source_code_index`;
  existing databases are migrated by recreating `packs`/`chunks` tables with the
  widened CHECK constraint.
- Updated schemas, CLI (`rag ingest --source-type source_code_index`),
  `PackManager`, and retrieval layers (FTS, semantic, hybrid, ranking) to
  recognize `source_code_index`.
- Source code packs are excluded from default unscoped searches (like
  `private_project`) so implementation details do not pollute general queries,
  but are returned when explicitly scoped via `--packs`.
- Added source-code-specific ignore patterns to `PackManager.ingest_path`:
  `storage/`, `data/`, `.local_llm_out/`, compiled artifacts, and binaries.
- Ingested `local-rag-core` source code:
  - `src/local_rag_core/**/*.py` → 31 chunks
  - `tests/**/*.py` → 15 chunks
  - `pyproject.toml` → 1 chunk
- Verified default search excludes source-code chunks while scoped search
  returns them with correct `source_type` attribution.
- Full test suite: 72 passing.

## 0.3.5 — 2026-06-16 (OPS.5 Browser Extension Pre-Check)

- **OPS.5 browser extension local-rag-core integration.** The Chrome extension in
  local-translator-agent now integrates with local-rag-core for context-aware
  webpage translation and explicit page saving.
- Added browser_extension/immersive_local/local_rag.js with settings management,
  read-only /search context retrieval (scoped to browser_saved), sensitive-domain
  filtering, and token-gated /packs/build page saving.
- Modified background_worker.js to fetch browser_saved context before translating
  and to expose a Save page to local-rag-core context-menu action.
- Modified content_web_translate.js to extract page title, main text, and URL when
  the user triggers save.
- Added local-rag-core settings UI to options.html / options.js: enable toggle,
  API URL, write token, and sensitive-domain blocklist.
- Added notifications permission to manifest.json for save-status feedback.
- All writes remain explicit and token-gated; the extension does not auto-save pages.

## 0.3.4 — 2026-06-16 (OPS.4 Translator Runtime Integration)

- **OPS.4 translator real runtime integration.** `local-translator-agent` now
  queries `local-rag-core` via its read-only HTTP API before translating.
- Added translator-side `services/local_rag_client.py` with
  `is_local_rag_available`, `search_local_rag`, and `format_local_rag_context`.
- Configurable via environment variables: `LOCAL_RAG_BASE_URL`,
  `LOCAL_RAG_ENABLED`, `LOCAL_RAG_PACKS`, `LOCAL_RAG_TIMEOUT_SECONDS`;
  defaults target `translator_pack` and `local_translator_agent_project`.
- Injected local-rag terminology/reference context into all translation paths:
  `/translate` (normal + precise), `/translate/followup`, `/explain`,
  `/session/{session_id}/explain-selection`, `/refine_translate`, and subtitle
  workflows (job start/resume, segment retranslate, batch term retranslate).
- Failures are swallowed: if `local-rag-core` is unreachable or returns errors,
  translation continues with the existing DB terminology / TM context.
- Debug logging records `chunk_id`, `pack_id`, `source_path`, and `score` for
  every local-rag hit.
- Added `tests/test_local_rag_client.py`: 13 tests covering availability,
  search, formatting, disabled state, empty query, HTTP error, connection error,
  and augmentation behavior.
- Fixed a pre-existing `migrate_tm` ordering bug: the `project_id` index on
  `term_conflict` is now created after the column is added, eliminating the
  import-time traceback on older `history.db` schemas.
- Ensured batch subtitle term retranslation explicitly injects the requested
  terms into the prompt.
- Translator validation: 30 targeted tests pass; new integration tests pass.

## 0.3.3 — 2026-06-16 (OPS.3 Dogfood: Eval Query Set + Router Fix)

- **OPS.3 real development workflow dogfood, task #3.** Established a fixed
  retrieval-evaluation query set and runner script.
- Added `eval_queries.json` with 10 queries covering project status, MCP
  read-only rationale, pack lifecycle, embedding backend, pipeline architecture,
  translator memory design, translation terms, browser-saved content, scoped
  search, and knowledge governance.
- Added `scripts/run_eval.py` to run the eval set through `RetrieverService`,
  check top-1 pack attribution and top-3 recall, record latency, and write a
  JSON report. Supports `--exclude-packs` (default `docs_test_pack,sys6_pack`)
  so temporary test packs do not pollute the quality baseline.
- Fixed a silent default-search bug: `RetrieverService.search` was auto-routing
  unscoped queries through `QueryRouter`, which only returned packs with
  `source_type='pack'`, excluding all `private_project` documentation from
  default hybrid/semantic/keyword searches.
- `src/local_rag_core/retrieve/hybrid.py`: removed the automatic router
  override. Default searches now query all enabled packs and respect the
  caller's `scope_private` / `scope_packs` exactly.
- `QueryRouter` remains available for future opt-in routing.
- Baseline after fixes: 10/10 queries pass top-1 and top-3 expectations
  (avg latency ~718 ms, excluding `docs_test_pack` and `sys6_pack`).
- Full validation: 72 tests passing, ruff clean.

## 0.3.2 — 2026-06-16 (OPS.3 Dogfood: Scope Filter Fix)

- **OPS.3 real development workflow dogfood, task #2.** Fixed the `--packs`
  scope filter so explicit pack scopes no longer leak unlisted
  `private_project` packs.
- `src/local_rag_core/db/fts.py`: keyword search now honors explicit
  `scope_packs` by only auto-including user private notes
  (`source_type='private'`) when `scope_private=True`. Unlisted
  `private_project` packs are excluded. Blanket private exclusion only applies
  when no explicit scope is supplied.
- `src/local_rag_core/retrieve/semantic.py`: vector search candidate
  resolution and SQLite post-filtering updated with the same explicit-scope
  semantics.
- Added `test_explicit_scope_excludes_unlisted_private_project` in
  `tests/test_hybrid_search.py` covering semantic, keyword, and
  `--no-private` explicit-pack cases.
- Full validation: 72 tests passing, ruff clean. CLI verification confirms
  `rag search "..." --packs local_rag_core_project` returns only
  `local_rag_core_project` chunks.

## 0.3.1 — 2026-06-16 (OPS.2 Knowledge Governance Complete)

- **OPS.2 knowledge governance complete.** Established long-term rules for
  organizing, ingesting, and maintaining content in `local-rag-core`.
- Added `KNOWLEDGE_GOVERNANCE.md` defining `source_type` boundaries, pack ID
  naming rules, ingestion scope/exclusions, temporary vs permanent policies,
  write boundaries (MCP read-only, writes via CLI/HTTP token), maintenance
  procedures, current pack registry, and an ingestion checklist.
- Updated `README.md` with a Knowledge Governance section and corrected the
  MCP implementation note (low-level `mcp.server.Server`, read-only by design).
- Ingested `local-llm-pipeline` documentation as
  `local_llm_pipeline_project` (`private_project`): 132 markdown files,
  1,860 chunks.
- Ingested `local-translator-agent` documentation as
  `local_translator_agent_project` (`private_project`): 79 markdown files,
  1,024 chunks.
- Ingestion was limited to `.md` files; source code, binaries, `.env`, `.venv`,
  `.git`, and build artifacts were excluded per governance rules.
- Verified post-ingestion health: 7 registered packs, 4,920 indexed chunks,
  real `bge-m3` embedding, `zvec` vector store, and `BGE-Reranker` backend.
- Fixed eval queries continue to return correct attribution:
  `chunk_id`, `pack_id`, `source_type`, `source_path`, and scores.
- `PROJECT_STATUS.md` and `OPS_PLAN.md` updated; OPS.2 marked done and OPS.3
  set as the next phase.
- 71 tests passing, ruff clean.

## 0.3.0 — 2026-06-16 (OPS.1 Runtime Acceptance Complete)

- **OPS.1 runtime acceptance complete.** Verified that local-rag-core is usable
  at runtime through its MCP server and equivalent CLI path.
- MCP server exposes exactly 4 read-only tools: `kb.health`, `kb.list_packs`,
  `kb.search`, `kb.get_chunk`. No write tools are registered.
- All three target tools (Claude Code, Codex, Gemini CLI) are configured to
  start `python -m local_rag_core.interfaces.mcp_server` from
  `C:\Users\Zero\local-rag-core` (symlink to the actual repository).
- Runtime verified via CLI: `rag pack list` returns 5 packs; hybrid searches
  return attributed results with `chunk_id`, `pack_id`, `source_type`,
  `source_path`, and scores; `rag chunk get` returns full content and metadata.
- Gemini CLI is configured but not part of the user's active workflow, so
  runtime invocation was not required.
- Updated `PROJECT_STATUS.md` to OPS.1 Complete and added detailed OPS.1
  verification results.
- Updated `OPS_PLAN.md` to mark OPS.1 as done and set OPS.2 as next.
- 71 tests passing, ruff clean, `rag health` reports 5 packs / 176 chunks.

## 0.2.0 — 2026-06-14/15 (SYSTEM + WORKFLOW Phases Complete)

All 7 SYS stages and 6 WORK stages verified. Core backends real (bge-m3 + Zvec + BGE-Reranker).


- **WORK.5 browser extension integration.** Created browser_saved pack (3
  pages, 10 chunks) demonstrating web content ingestion and pre-summarization
  context retrieval. Created BROWSER_INTEGRATION.md with HTTP API flow,
  security rules (no auto-save, domain filtering, token auth, localhost-only).
- **WORK.6 multi-tool shared base operating.** All 5 tools (Claude Code,
  Codex, Gemini CLI, Translator, Browser Extension) now share the same
  knowledge base: 5 packs, 176 chunks across all domains.
- SYSTEM + WORKFLOW phases complete. 12 commits, 71 tests passing, ruff clean.
- All three core backends real (bge-m3 + Zvec + BGE-Reranker).
- Ready for long-term operation.

###— 2026-06-15 (WORK.4 Translator Integrated)

- **WORK.4 translator integration.** Created translator_pack with tech/AI
  terminology (9 terms), Nishida Kitaro philosophy glossary (8 terms),
  3 translation profiles (tech-docs, philosophy, general), and 4 sample
  translation history entries with user corrections.
- Scoped retrieval verified: terminology consistency, historical
  translation recall, and profile-specific rules all queryable.
- 4 packs, 166 chunks total. 71 tests passing, ruff clean.

###— 2026-06-15 (WORK.3 Project Knowledge Populated)

- **WORK.3 project knowledge base populated.** Ingested 118 chunks from
  local-rag-core's own documentation (README, CLAUDE.md, PROJECT_STATUS,
  CHANGELOG, MCP_INTEGRATION, docs/plans/) as private_project.
- --no-private correctly excludes project docs; other packs unaffected.
- Q&A verified: project phase, MCP tools, pack lifecycle all hit correct
  source documents with proper source_type attribution.
- Full source code intentionally NOT ingested (deferred).
- 71 tests passing, ruff clean.

###— 2026-06-15 (WORK.2 Multi-Tool MCP Integration)

- **WORK.2 multi-tool integration.** Added local-rag-core MCP server to
  Codex (~/.codex/config.toml) and Gemini CLI (~/.gemini/settings.json).
  Created MCP_INTEGRATION.md with configuration snippets for all three tools
  plus HTTP API fallback.
- All tools share the same SQLite + Zvec backend; chunk IDs are content-hash
  stable ensuring consistent results across Claude Code, Codex, and Gemini.

###— 2026-06-15 (WORK.1 Claude Code Integrated)

- **WORK.1 Claude Code integration.** Added local-rag-core MCP server to
  ~/.claude/mcp.json (takes effect on restart). All 4 tools verified
  operational: kb.health, kb.list_packs, kb.search, kb.get_chunk.
- Created CLAUDE.md with pre-modification workflow: Claude Code must query
  local-rag-core before modifying code.
- MCP remains strictly read-only (zero write tools exposed).
- SYSTEM + WORK.1 complete. 71 tests passing, ruff clean.

###— 2026-06-15 (SYS.7 MCP/HTTP Interfaces Verified)

- **SYS.7 MCP/HTTP interface standalone smoke test passed.** MCP server
  exposes exactly 4 read-only tools (kb.health, kb.list_packs, kb.search,
  kb.get_chunk) with zero write tools. HTTP API read endpoints all return
  200; all 6 write endpoints require token authentication.
- SYSTEM phase complete: all 7 SYS stages verified. All three core backends
  (bge-m3 embedding, Zvec vector, BGE-Reranker) running real, not mock.
  71 tests passing, ruff clean.
- Ready for WORKFLOW phase: external agent integration.

###— 2026-06-15 (SYS.6 Pack Lifecycle Verified)

- **SYS.6 pack lifecycle verified.** Full build → export → import round-trip
  confirmed with chunk_id stability and manifest preservation.
- Chunk IDs are content-hash stable across export/import cycles
  (sys6_pack:7eb4aec9b292c901 → identical after round-trip).
- Export archive contains manifest.json, chunks.sqlite, full Zvec index,
  and source documents.
- Cross-contamination check: importing a pack does not affect other packs.
- 71 tests passing, ruff clean.

###— 2026-06-15 (SYS.5 BGE-Reranker Verified)

- **SYS.5 BGE-Reranker verified.** Real cross-encoder reranking via
  BAAI/bge-reranker-large loaded through sentence_transformers.CrossEncoder.
- Reranker backend now reports `bge-reranker` (was: mock). All search results
  carry real rerank_score values with continuous cross-encoder scoring.
- Refactored BgeReranker from FlagEmbedding.FlagReranker to
  sentence_transformers.CrossEncoder — eliminates FlagEmbedding dependency
  and transformers compatibility issues (prepare_for_model).
- Updated pyproject.toml: rerank extra now uses sentence-transformers.
- Updated diagnostics to check CrossEncoder availability.
- Fixed test_cli_health and test_reranker for new backend.
- 71 tests passing, ruff clean.

###— 2026-06-15 (SYS.4B bge-m3 Verified)

- **SYS.4B bge-m3 real embedding verified.** BAAI/bge-m3 model loaded, real
  embeddings generated, semantic search validated against keyword search.
- Decisive test: keyword search returns nothing for natural-language queries;
  semantic search returns correct, topically-relevant results with real
  similarity scores (sim=0.8455 for exact match, semantic=0.5551 for
  cross-domain match).
- Model cached at `E:\AI\huggingface\hub\`. First download ~42 min; cached
  load ~6-8s; single query embedding <0.2s; batch 5 docs 0.2s.
- Embedding backend now real bge-m3 (mock still available via config).
- 71 tests passing, ruff clean.

###— 2026-06-15 (SYS.4A Embedding Preflight)

- **SYS.4A embedding preflight complete.** Added `LOCAL_RAG_EMBEDDING_BACKEND`
  env var (mock/bge-m3/auto) and `LOCAL_RAG_MODEL_CACHE` config options.
  `BgeM3Embedder` and `get_system_status` both respect the config.
- Added 5 preflight tests (no model download required): mock-by-default,
  mock-override, bge-m3 config, fallback explicitness, health clarity.
- Updated README.md with §6 Embedding Backend Modes, config reference table,
  install commands, and expected health output.
- Updated diagnostics to respect `LOCAL_RAG_EMBEDDING_BACKEND` override.
- Real bge-m3 semantic quality not yet verified — deferred to SYS.4B.

###— 2026-06-14 (SYS.3 Zvec Persistence Verified)

- **SYS.3 Zvec persistence verified.** Confirmed Zvec writes real native index
  files (segments, manifest, idmap, deletion log), NOT JSON fallback.
  Standalone process successfully opened persisted collection and queried
  with scored results — index survives restart.
- Index location: `storage/zvec/<pack_id>/` with native Zvec binary structure.

###— 2026-06-14 (SYS.2 CLI Closed-Loop Verified)

- **SYS.2 CLI closed-loop validation passed.** Full pack lifecycle verified
  with 5-document test pack: ingest, keyword/hybrid search, chunk get,
  disable (exclusion confirmed), enable (restoration confirmed).
- All search results carry chunk_id, source_type, pack_id, and score.
- Q&A retrieval check: architecture, MCP read-only rationale, and pack
  lifecycle questions all hit correct source documents.
- Added `tmp_sys2_docs/` to `.gitignore`.
- Updated PROJECT_STATUS.md with SYS.2 verification results.

###— 2026-06-14 (SYS.1 Baseline)

- **System baseline frozen.** All checks passing, capability boundaries
  documented, mock/real backend status recorded.
- Established local knowledge library foundation skeleton:
  SQLite registry, FTS5 keyword search, pack registration/enable/disable,
  CLI (health, pack list, ingest, search, chunk get, enable/disable).
- Zvec vector backend dependency available; embedding and reranker remain
  mock (bge-m3 and BGE-Reranker models ready but not yet loaded).
- MCP and API dependencies available; tools registered but not yet
  independently smoke-tested.
- Added `.local_llm_out/` to `.gitignore`.
- Created `PROJECT_STATUS.md` with phase tracking and capability boundaries.
- 66 tests passing, ruff clean, git status clean.
- Harden pack IDs, archive extraction, managed paths, and sensitive-file
  exclusions.
- Require token authentication and allowed filesystem roots for HTTP writes.
- Make embedding and reranker model loading offline-only by default.
- Keep chunk attribution distinct per source and remove stale chunks and
  vectors during re-ingestion.
- Align semantic search scope behavior with keyword search.
- Update the optional Zvec backend for the 0.5 API.
- Add CI, regression tests, and an MIT license.
