# Knowledge Governance — local-rag-core v0.4.0

Current: 22 packs, 67,380 chunks, 20 enabled. Updated: 2026-06-20.

---

## 1. Pack Inventory

### Ethics/Philosophy (7 packs, 58,368 chunks)
rinri_books_pack (30,611), rinri_thesis_pack (21,226), rinri_japanese_pack (3,557),
rinri_aesthetics_pack (1,137), rinri_chinese_pack (967), rinri_english_pack (813),
nishida_papers_pack (57)

### Windows Projects (5 packs)
local_llm_pipeline_project (6,082), local_translator_agent_project (1,024),
local_durable_agent_project (625), local_browser_agent_mcp_project (469),
llm_proxy_project (21)

### local-rag-core Self (2 packs)
local_rag_core_project (659), local_rag_core_source (51)

### Zero12 (4 packs)
ai_workstation_pack (11), auto_translate_project (5),
crewai_workbench_project (4), claude_proxy_project (3)

### Translation + Web (2 packs)
translator_pack (11), browser_saved (10)

### Disabled (2 packs)
docs_test_pack (33), sys6_pack (4)

---

## 2. Naming Conventions
- Project docs: <project>_project (private_project)
- Source code: <project>_source (source_code_index)
- Research papers: rinri_<topic>_pack (pack)
- Translation: translator_pack
- Web: browser_saved
- Test: disable after use

## 3. Privacy
- private_project packs: private, never exported
- rinri packs: personal, export with caution
- Test packs: disabled, not in search

## 4. Exclusions
.git, .venv, node_modules, pycache, secrets, API keys,
model cache, build artifacts, downloads, cookies

## 5. Maintenance
- Weekly: rag health --strict + rag integrity check
- Monthly: full backup + eval
- After milestone: refresh project pack
- MCP: permanently read-only (4 tools)