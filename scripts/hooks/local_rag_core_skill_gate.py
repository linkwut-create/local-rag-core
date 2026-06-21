"""Claude Code hook reminder for local-rag-core maintenance work.

The hook is intentionally advisory. It never blocks a prompt and never modifies
project files or knowledge-base data. It only prints a short reminder when a
prompt appears to involve local-rag-core maintenance, verification, or release
work.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

PROJECT_MARKERS = {
    "AGENTS.md",
    "CLAUDE.md",
    "pyproject.toml",
    "src",
    "tests",
}

MAINTENANCE_TERMS = (
    "change",
    "fix",
    "modify",
    "edit",
    "implement",
    "test",
    "verify",
    "release",
    "publish",
    "push",
    "commit",
    "hook",
    "skill",
    "mcp",
    "rag",
    "修",
    "改",
    "做",
    "实现",
    "测试",
    "验证",
    "发布",
    "推送",
    "提交",
    "收尾",
)


def _read_payload() -> dict[str, Any]:
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _payload_text(payload: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ("prompt", "user_prompt", "message", "transcript_path", "hook_event_name"):
        value = payload.get(key)
        if isinstance(value, str):
            parts.append(value)
    return "\n".join(parts).lower()


def _looks_like_project(cwd: Path) -> bool:
    if cwd.name.lower() != "local-rag-core":
        return False
    return all((cwd / marker).exists() for marker in PROJECT_MARKERS)


def main() -> int:
    payload = _read_payload()
    cwd_value = payload.get("cwd") if isinstance(payload.get("cwd"), str) else os.getcwd()
    cwd = Path(cwd_value).resolve()

    if not _looks_like_project(cwd):
        return 0

    text = _payload_text(payload)
    if not text or not any(term in text for term in MAINTENANCE_TERMS):
        return 0

    message = (
        "local-rag-core: use the local-rag-core-maintainer skill before edits; "
        "run kb.health, kb.list_packs, and kb.search for the task topic. "
        "Keep MCP read-only and do not edit storage/, data/packs/, or "
        "data/private_kb/ directly."
    )
    print(message, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
