# KNOWLEDGE_ONBOARDING_PLAN.md

# local-rag-core Formal Knowledge Onboarding Plan

## Purpose

Define the orderly process for inventorying, classifying, and ingesting
user local projects and documents now that local-rag-core has reached
personal-stable baseline.

No new features, architecture changes, or MCP tool extensions.

---

## Current State (2026-06-21)

```text
Version:    0.4.0
Tag:        v0.4.0-personal-stable
Packs:      22 registered, 69341 chunks
Enabled:    20 enabled, 2 disabled
Backends:   bge-m3 (real) + Zvec (real) + BGE-Reranker (real)
Tests:      105 passed
Integrity:  7/7 OK
Strict:     ready=true
```

System is ready for formal knowledge onboarding.

---

## Onboarding Principles

1. Inventory first, ingest second
2. Classify before executing
3. Batch by related content
4. Validate retrieval after each batch
5. No automatic scanning - user confirms each batch

---

## Process

### Phase 1: Inventory
List all document directories and project repos worth indexing.
Exclude: .git, .venv, node_modules, __pycache__, binaries, secrets.

### Phase 2: Classify
Assign source_type and pack_id to each content group.

### Phase 3: Name
Use conventions: <project>_project (private_project), <project>_source (source_code_index), <topic>_pack (pack).

### Phase 4: Batch Ingest
rag ingest <dir> --pack <id> --source-type <type>

### Phase 5: Validate
rag search and run_eval.py after each batch.

### Phase 6: Backup
Create fresh backup after significant ingestion.

---

## Prohibited

- No bulk source code ingestion without filtering
- No automatic browser history ingestion
- No un-curated chat log ingestion
- No AI-driven auto-ingestion decisions
- No private_project in source releases

---

## Maintenance Cadence

Daily: Ingest new files as needed
Weekly: rag health --strict + rag integrity --deep
Monthly: Full backup + eval + ops_verify.py + git push --mirror origin
After upgrades: Full test suite
During development: pytest -m "not real_model"
