# Changelog

## 0.2.0 — 2026-06-14 (SYS.1 Baseline)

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
