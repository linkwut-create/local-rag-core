---
name: local-rag-core-maintainer
description: Maintain and verify the local-rag-core project. Use when working in this repository on code changes, documentation changes, MCP integration, pack lifecycle, backup or restore guidance, release readiness, GitHub publication, or operational verification.
---

# local-rag-core Maintainer

Use this skill before changing `local-rag-core` or judging whether it is ready
for normal use.

## Required First Steps

1. Call `kb.health`.
2. Call `kb.list_packs`.
3. Search the knowledge base for project goals:

   ```text
   kb.search "local-rag-core project purpose and design goals"
   ```

4. Search for the concrete topic being changed, for example:

   ```text
   kb.search "diagnostics health strict backend cache"
   kb.search "pack lifecycle export import boundaries"
   kb.search "MCP read only tool schema"
   ```

5. Summarize the retrieved context before proposing or editing files.

If MCP is unavailable, state that explicitly and fall back to reading
`AGENTS.md`, `CLAUDE.md`, `PROJECT_STATUS.md`, `README.md`, and the relevant
source or test files.

## Hard Boundaries

- Treat MCP as read-only.
- Do not modify `storage/`, `data/packs/`, or `data/private_kb/` directly.
- Do not bypass the pack lifecycle. Use `rag pack ...` commands for pack
  build, export, import, enable, and disable flows.
- Do not change MCP tool schemas without updating `AGENTS.md`, `CLAUDE.md`,
  and `MCP_INTEGRATION.md`.
- Do not expose secrets, real tokens, private documents, or local-only runtime
  caches in public docs or release notes.
- Keep local settings such as `.claude/settings.local.json` and
  `.codex/config.toml` machine-local unless the user explicitly asks to share
  sanitized examples.

## Normal Verification Lanes

For small documentation or hook-only changes:

```powershell
python scripts/hooks/local_rag_core_skill_gate.py
git diff --check
```

For code or behavior changes:

```powershell
ruff check .
pytest -m "not real_model"
```

For release or readiness checks:

```powershell
ruff check .
pytest
rag health --strict
rag integrity --deep
python scripts/run_eval.py
python scripts/ops_verify.py
```

Use the smallest lane that proves the change. Report skipped checks clearly.

## GitHub and Release Work

Before pushing or publishing, run a tracked-file privacy check:

```powershell
git grep -I -n -E "sk-[A-Za-z0-9_-]{10,}|ghp_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|BEGIN (RSA|OPENSSH|EC|DSA) PRIVATE KEY|password\\s*=|token\\s*=|api[_-]?key\\s*=" -- .
git status --short
git diff --check
```

If a match is only a placeholder or test fixture, say so explicitly.

## Output Expectations

- Lead with current status and risks.
- Separate required fixes from optional polish.
- Give exact commands and file paths when useful.
- When work is complete, say what was changed, what was verified, and what
  remains outside the scope.
