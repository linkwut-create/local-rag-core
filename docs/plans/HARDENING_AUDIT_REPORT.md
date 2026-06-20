# HARDENING AUDIT REPORT

See STABLE_HARDENING_PLAN.md for full details.

8 stages complete. 95 tests, ruff clean, integrity OK.

## Post-Stable Current Snapshot (2026-06-21)

The HARD.0/HARD.8 facts below are retained as the historical hardening audit.
The current live knowledge base has since grown through formal onboarding:

- Version: 0.4.0
- Tag: v0.4.0-personal-stable
- Packs: 22 registered (20 enabled, 2 disabled)
- Chunks: 69341 indexed
- Backends: bge-m3 + Zvec + BGE-Reranker (all real)
- Strict readiness: true
- Integrity: 7/7 OK
- Git mirror remote: D:\AIProjects\cache\local-rag-core.git
- Tests: 105 passed on the full suite; fast development lane is
  `pytest -m "not real_model"`

## Execution Summary

| Stage | Commit | Key Change |
|-------|--------|------------|
| HARD.0 | 94a4ba3 | Baseline audit, 12 defects, STABLE_HARDENING_PLAN.md |
| HARD.1 | 64e0d87 | mcp SDK fix, [all] extra, test importorskip, README |
| HARD.2 | ed77714 | MCP detection fix, per-backend diag, strict_ready |
| HARD.3 | fdc6caa | MCP exact-4-tool test, HTTP 6-endpoint auth gating |
| HARD.4 | ac6234e | 5x utcnow() fix, OPS_PLAN fix, CHANGELOG merge |
| HARD.5 | e1e3cbd | rag integrity check, schema_version table |
| HARD.6 | 9b6b4e7 | git bundle (8 refs), gitignore |
| HARD.7+8 | fdaa9ba | Final docs, project status, changelog |

## Defects Fixed (12/12)

1. datetime.utcnow() x5 -> datetime.UTC (HARD.4)
2. MCP detection fastmcp -> mcp.server.Server (HARD.2)
3. No git remote -> git bundle 8 refs (HARD.6)
4. CHANGELOG v0.2.0 x13 -> merged (HARD.4)
5. OPS_PLAN OPS.7/8 stale -> DONE (HARD.4)
6. README FlagEmbedding -> CrossEncoder (HARD.1)
7. No [all] extra -> added (HARD.1)
8. Backup data-layer only -> integrity+schema (HARD.5)
9. No schema_version -> schema_version table (HARD.5)
10. No concurrency control -> deferred (single-user)
11. No integrity check -> rag integrity check (HARD.5)
12. Manual tar/cp -> documented + git bundle (HARD.6)

## Final State

- Tests: 95 passed (was 90), ruff clean
- Backends: bge-m3 + Zvec + BGE-Reranker (all real)
- MCP: available (mcp.server.Server)
- Strict ready: true, failures=[]
- Integrity: 7/7 OK
- Packs: 8 registered, 5193 chunks
- Git: clean tree, bundle with 8 refs
- Schema: version 1 recorded

## Remaining User Actions

1. Create tag: git tag -a v0.4.0-personal-stable
2. Configure remote (optional): git remote add origin
3. Run: python scripts/ops_verify.py
4. Run: python scripts/run_eval.py
5. Create fresh backup per BACKUP_RESTORE.md

## Project Status

Development mode: closed
Stable maintenance mode: active
MCP: permanently read-only
