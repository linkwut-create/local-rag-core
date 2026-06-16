# Knowledge Governance

This document defines the rules for organizing, ingesting, and maintaining
content inside `local-rag-core`. It is the operational reference for **OPS.2:
Knowledge Governance**.

---

## 1. Source Types

Every chunk in the knowledge base carries a `source_type`. The type determines
how the content should be used, scoped, and retained.

| `source_type` | Purpose | Lifecycle |
|---------------|---------|-----------|
| `private_project` | Documentation of a project you are actively maintaining. | Long-term; re-ingested when the project evolves. |
| `pack` | Reusable, shareable documentation package. | Long-term; versioned; can be exported/imported. |
| `translator_pack` | Translation terminology, profiles, and history. | Long-term; updated incrementally. |
| `browser_saved` | Web pages explicitly saved by the user. | Long-term; manually curated. |
| `browser_context` | Temporary context from the current web page. | Session-only; not persisted. |
| `source_code_index` | Indexed source code (not yet enabled). | TBD; will require explicit scope and exclusion rules. |
| `scratch` | Temporary experimental material. | Short-term; deleted or promoted after validation. |

### Choosing a Source Type

- **Project docs** (README, CLAUDE.md, PROJECT_STATUS, CHANGELOG, docs/):
  use `private_project`.
- **Reusable tutorials, framework docs, methodologies**: use `pack`.
- **Translation assets**: use `translator_pack`.
- **Web content the user explicitly saved**: use `browser_saved`.
- **Web content used only for the current task**: use `browser_context`.
- **Temporary notes or experiments**: use `scratch`.

---

## 2. Pack ID Naming Rules

A `pack_id` uniquely identifies a registered pack. Follow these conventions:

| Content | Pack ID Pattern | Example |
|---------|-----------------|---------|
| Active project docs | `<project_name>_project` | `local_rag_core_project` |
| Reusable doc package | `<topic>_pack` | `fastapi_docs_pack` |
| Translation assets | `translator_pack` | `translator_pack` |
| Browser saved pages | `browser_saved` | `browser_saved` |
| Source code index (future) | `<project_name>_source` | `local_rag_core_source` |

Rules:

1. Use lowercase alphanumeric characters, underscores, and hyphens.
2. Do not use spaces or special characters.
3. Keep pack IDs stable across re-ingestions so that references survive.
4. A pack ID must not imply it is a system pack unless it really is.

---

## 3. Ingestion Scope

### 3.1 Always Include

For `private_project`, ingest:

- `README.md`
- `CLAUDE.md`
- `PROJECT_STATUS.md`
- `CHANGELOG.md`
- `MCP_INTEGRATION.md` / `BROWSER_INTEGRATION.md` / similar integration docs
- `docs/**/*.md`
- Release notes (`RELEASE_NOTES*.md`)

### 3.2 Always Exclude

Never ingest:

- `.git/`
- `.venv/` / `venv/` / `__pycache__/`
- `node_modules/`
- `storage/`
- `data/packs/`
- `dist/`, `build/`
- `.env` and other secret files
- Large binary files
- Generated lock files (`package-lock.json`, `poetry.lock`, etc.) unless explicitly needed

### 3.3 Source Code

Source code is **not ingested by default**. Full source ingestion:

- Inflates chunk count.
- Introduces retrieval noise.
- Risks referencing stale implementations.

If source-code indexing is needed later, it will use a separate
`source_code_index` source type with strict filters.

---

## 4. Temporary vs Permanent

| Permanent | Temporary |
|-----------|-----------|
| `private_project` docs | `browser_context` |
| `pack` | `scratch` |
| `translator_pack` | Unsaved web page summaries |
| `browser_saved` | One-off pasted text |

AI tools **must not** auto-promote temporary context to permanent packs.
Promotion requires explicit user confirmation.

---

## 5. Write Boundaries

- **MCP tools are read-only.** They cannot ingest, delete, export, import, or
  modify packs.
- **Writes go through CLI or HTTP API with token authentication.**
- **Browser content is temporary by default.** Manual save is required for
  `browser_saved`.
- **Re-ingestion removes stale chunks** for the same pack/project ID.

---

## 6. Maintenance

### 6.1 Re-ingestion

When a project document changes, re-ingest the project directory with the same
pack ID. The system will remove stale chunks and index the new content.

```bash
rag ingest /d/AIProjects/projects/local-llm-pipeline \
  --pack local_llm_pipeline_project \
  --source-type private_project
```

### 6.2 Disabling Packs

Disable a pack instead of deleting it when it becomes temporarily irrelevant:

```bash
rag pack disable local_llm_pipeline_project
```

### 6.3 Evaluation

Before each major change, run the fixed evaluation queries (OPS.7) to ensure
retrieval quality has not degraded.

---

## 7. Current Pack Registry

| Pack ID | source_type | Description |
|---------|-------------|-------------|
| `docs_test_pack` | `pack` | Test pack for system validation. |
| `sys6_pack` | `pack` | SYS.6 pack lifecycle test pack. |
| `local_rag_core_project` | `private_project` | local-rag-core project documentation. |
| `translator_pack` | `pack` | Translation terminology and history. |
| `browser_saved` | `pack` | Curated web pages saved by the user. |
| `local_llm_pipeline_project` | `private_project` | local-llm-pipeline project documentation. |
| `local_translator_agent_project` | `private_project` | local-translator-agent project documentation. |

---

## 8. Checklist for Adding New Material

Before ingesting new content, confirm:

- [ ] The `source_type` is correct.
- [ ] The `pack_id` follows naming rules.
- [ ] The content does not contain secrets or sensitive files.
- [ ] Source code is excluded unless using `source_code_index`.
- [ ] The pack is not a duplicate of an existing pack.
- [ ] You have run `rag health` after ingestion.
