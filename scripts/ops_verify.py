#!/usr/bin/env python3
"""Run local-rag-core operational smoke checks.

This script validates the local knowledge substrate used by AI entrypoints:

- diagnostics and backend status
- expected pack availability
- MCP tool list stays read-only
- MCP stdio launch path can initialize and list tools
- HTTP read endpoints work in-process
- fixed retrieval eval remains green
- AI tool configs contain usable local-rag-core MCP entries when present
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from local_rag_core.diagnostics import get_system_status
from local_rag_core.interfaces import mcp_server
from local_rag_core.interfaces.api import app
from local_rag_core.packs.manager import PackManager
from scripts.run_eval import run_eval

EXPECTED_MCP_TOOLS = {
    "kb.health",
    "kb.list_packs",
    "kb.search",
    "kb.get_chunk",
}
FORBIDDEN_MCP_TOKENS = {
    "ingest",
    "import",
    "export",
    "delete",
    "remove",
    "reindex",
    "write",
    "download",
    "project",
    "build",
    "enable",
    "disable",
}
EXPECTED_PACKS = {
    "local_rag_core_project",
    "translator_pack",
    "browser_saved",
    "local_llm_pipeline_project",
    "local_translator_agent_project",
    "local_rag_core_source",
}
MCP_SERVER_ID = "local-rag-core"
MCP_MODULE = "local_rag_core.interfaces.mcp_server"
MCP_PROTOCOL_VERSION = "2024-11-05"
MCP_STDIO_TIMEOUT_SEC = 30.0


def check(name: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"name": name, "ok": ok, "detail": detail}


def check_health() -> dict[str, Any]:
    status = get_system_status()
    observability_keys = {
        "disabled_packs",
        "pack_status_counts",
        "pack_source_type_counts",
        "chunk_source_type_counts",
        "latest_pack_update",
        "latest_chunk_created",
        "latest_audit_action",
        "latest_audit_target",
        "latest_audit_at",
    }
    missing_observability = sorted(observability_keys - status.keys())
    ok = (
        status["database"] == "OK"
        and status["fts5"] == "OK"
        and status["registered_packs"] >= 1
        and status["indexed_chunks"] >= 1
        and not missing_observability
        and isinstance(status["pack_status_counts"], dict)
        and isinstance(status["pack_source_type_counts"], dict)
        and isinstance(status["chunk_source_type_counts"], dict)
    )
    detail = (
        f"database={status['database']} fts5={status['fts5']} "
        f"embedding={status['embedding_backend']} vector={status['vector_backend']} "
        f"reranker={status['reranker_backend']} packs={status['registered_packs']} "
        f"chunks={status['indexed_chunks']} disabled={status['disabled_packs']} "
        f"source_types={status['chunk_source_type_counts']} "
        f"missing_observability={missing_observability or 'none'}"
    )
    return check("health", ok, detail)



def check_strict_readiness() -> dict[str, Any]:
    """Verify strict readiness — no fallback allowed in production."""
    from local_rag_core.diagnostics import get_system_status
    status = get_system_status()
    ok = status.get("strict_ready", False)
    failures = status.get("strict_failures", [])
    detail = "strict_ready=" + str(ok) + " failures=" + str(failures) if failures else "strict_ready=True"
    return check("strict_readiness", ok, detail)


def check_packs() -> dict[str, Any]:
    packs = {pack.pack_id for pack in PackManager().registry.list_packs()}
    missing = sorted(EXPECTED_PACKS - packs)
    return check(
        "expected_packs",
        not missing,
        f"missing={missing or 'none'} total={len(packs)}",
    )


async def _mcp_tool_names() -> list[str]:
    tools = await mcp_server.list_tools()
    return [tool.name for tool in tools]


def check_mcp_tools() -> dict[str, Any]:
    names = set(asyncio.run(_mcp_tool_names()))
    missing = sorted(EXPECTED_MCP_TOOLS - names)
    extra = sorted(names - EXPECTED_MCP_TOOLS)
    forbidden = sorted(
        name
        for name in names
        for token in FORBIDDEN_MCP_TOKENS
        if token in name.lower()
    )
    ok = not missing and not extra and not forbidden
    detail = (
        f"tools={sorted(names)} missing={missing or 'none'} "
        f"extra={extra or 'none'} forbidden={forbidden or 'none'}"
    )
    return check("mcp_read_only_tools", ok, detail)


def _mcp_line(payload: dict[str, Any]) -> bytes:
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    return f"{body}\n".encode()


async def _read_mcp_line(
    reader: asyncio.StreamReader,
    timeout_sec: float,
) -> dict[str, Any]:
    line = await asyncio.wait_for(reader.readline(), timeout=timeout_sec)
    if not line:
        raise RuntimeError("MCP server closed stdout before sending a response")
    return json.loads(line.decode("utf-8"))


async def _read_stderr_excerpt(
    proc: asyncio.subprocess.Process,
    timeout_sec: float = 1.0,
) -> str:
    if proc.stderr is None:
        return ""
    try:
        data = await asyncio.wait_for(proc.stderr.read(4096), timeout=timeout_sec)
    except TimeoutError:
        return ""
    return data.decode("utf-8", errors="replace").strip()


async def _mcp_stdio_tool_names(
    command: str,
    args: list[str],
    cwd: Path,
    timeout_sec: float = MCP_STDIO_TIMEOUT_SEC,
) -> list[str]:
    proc = await asyncio.create_subprocess_exec(
        command,
        *args,
        cwd=str(cwd),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        if proc.stdin is None or proc.stdout is None:
            raise RuntimeError("failed to open MCP stdio pipes")

        init_request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "local-rag-core-ops-verify", "version": "1.0"},
            },
        }
        proc.stdin.write(_mcp_line(init_request))
        await asyncio.wait_for(proc.stdin.drain(), timeout=timeout_sec)
        init_response = await _read_mcp_line(proc.stdout, timeout_sec)
        if "error" in init_response:
            raise RuntimeError(f"initialize failed: {init_response['error']}")

        initialized = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        proc.stdin.write(_mcp_line(initialized))
        await asyncio.wait_for(proc.stdin.drain(), timeout=timeout_sec)

        list_request = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
        proc.stdin.write(_mcp_line(list_request))
        await asyncio.wait_for(proc.stdin.drain(), timeout=timeout_sec)
        list_response = await _read_mcp_line(proc.stdout, timeout_sec)
        if "error" in list_response:
            raise RuntimeError(f"tools/list failed: {list_response['error']}")

        tools = list_response.get("result", {}).get("tools", [])
        if not isinstance(tools, list):
            raise RuntimeError("tools/list result did not contain a tools list")
        return [str(tool.get("name", "")) for tool in tools if isinstance(tool, dict)]
    except Exception:
        stderr_excerpt = await _read_stderr_excerpt(proc)
        if stderr_excerpt:
            raise RuntimeError(f"MCP stdio launch failed; stderr={stderr_excerpt}") from None
        raise
    finally:
        if proc.returncode is None:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), timeout=5)
            except TimeoutError:
                proc.kill()
                await proc.wait()


def _canonical_mcp_launch(repo_root: Path) -> tuple[str, list[str], Path, str]:
    config_path = repo_root / ".mcp.json"
    if config_path.exists():
        entry, error = _entry_from_mcp_json(config_path)
        if error is None and entry is not None:
            command = str(entry.get("command", "python"))
            args = [str(arg) for arg in entry.get("args", [])]
            cwd = Path(str(entry.get("cwd", repo_root)))
            return command, args, cwd, str(config_path)

    return sys.executable or "python", ["-m", MCP_MODULE], repo_root, "fallback"


def check_mcp_stdio_launch(repo_root: Path) -> dict[str, Any]:
    command, args, cwd, source = _canonical_mcp_launch(repo_root)
    if shutil.which(command) is None and not Path(command).exists():
        return check(
            "mcp_stdio_launch",
            False,
            f"source={source} command not found: {command}",
        )

    try:
        names = set(asyncio.run(_mcp_stdio_tool_names(command, args, cwd)))
    except Exception as exc:
        return check("mcp_stdio_launch", False, f"source={source} error={exc}")

    missing = sorted(EXPECTED_MCP_TOOLS - names)
    extra = sorted(names - EXPECTED_MCP_TOOLS)
    forbidden = sorted(
        name
        for name in names
        for token in FORBIDDEN_MCP_TOKENS
        if token in name.lower()
    )
    ok = not missing and not extra and not forbidden
    detail = (
        f"source={source} tools={sorted(names)} missing={missing or 'none'} "
        f"extra={extra or 'none'} forbidden={forbidden or 'none'}"
    )
    return check("mcp_stdio_launch", ok, detail)


def check_http_read_endpoints() -> dict[str, Any]:
    try:
        from fastapi.testclient import TestClient
    except Exception as exc:  # pragma: no cover - optional dependency guard
        return check("http_read_endpoints", False, f"TestClient unavailable: {exc}")

    client = TestClient(app)
    health = client.get("/health")
    packs = client.get("/packs")
    search = client.post(
        "/search",
        json={
            "query": "local-rag-core MCP read-only tools",
            "limit": 3,
            "mode": "hybrid",
            "scope_private": True,
            "scope_packs": ["local_rag_core_project"],
            "rerank": "none",
        },
    )
    ok = health.status_code == 200 and packs.status_code == 200 and search.status_code == 200
    if ok and search.json():
        chunk_id = search.json()[0]["chunk_id"]
        chunk = client.get(f"/chunks/{chunk_id}")
        ok = chunk.status_code == 200
        detail = (
            f"health={health.status_code} packs={packs.status_code} "
            f"search={search.status_code} chunk={chunk.status_code}"
        )
    else:
        detail = (
            f"health={health.status_code} packs={packs.status_code} "
            f"search={search.status_code} results={len(search.json()) if search.status_code == 200 else 'n/a'}"
        )
    return check("http_read_endpoints", ok, detail)


def _read_json_file(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        loaded = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return None, f"invalid JSON: {exc}"
    if not isinstance(loaded, dict):
        return None, "top-level JSON is not an object"
    return loaded, None


def _entry_from_mcp_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    loaded, error = _read_json_file(path)
    if error or loaded is None:
        return None, error
    servers = loaded.get("mcpServers")
    if not isinstance(servers, dict):
        return None, "missing mcpServers"
    entry = servers.get(MCP_SERVER_ID)
    if not isinstance(entry, dict):
        return None, f"missing {MCP_SERVER_ID}"
    return entry, None


def _validate_mcp_entry(entry: dict[str, Any]) -> tuple[bool, str]:
    command = entry.get("command")
    args = entry.get("args")
    cwd = entry.get("cwd")
    command_name = str(command).replace("/", "\\").rsplit("\\", 1)[-1].lower()
    has_command = isinstance(command, str) and command_name in {"python", "python.exe"}
    has_module = isinstance(args, list) and MCP_MODULE in [str(arg) for arg in args]
    has_cwd = isinstance(cwd, str) and "local-rag-core" in cwd
    ok = has_command and has_module and has_cwd
    return ok, f"command={has_command} module={has_module} cwd={has_cwd}"


def _check_json_mcp_config(name: str, candidates: list[Path]) -> dict[str, Any]:
    readable = [path for path in candidates if path.exists()]
    if not readable:
        return check(name, True, "skipped: no readable config")

    details: list[str] = []
    ok_any = False
    for path in readable:
        entry, error = _entry_from_mcp_json(path)
        if error or entry is None:
            details.append(f"{path}: {error}")
            continue
        ok, detail = _validate_mcp_entry(entry)
        ok_any = ok_any or ok
        details.append(f"{path}: {detail}")
    return check(name, ok_any, "; ".join(details))


def _candidate_codex_configs() -> list[Path]:
    candidates: list[Path] = []
    env_home = os.getenv("CODEX_HOME")
    if env_home:
        candidates.append(Path(env_home) / "config.toml")
    candidates.append(Path.home() / ".codex" / "config.toml")
    candidates.append(Path("D:/AIProjects/cache/.codex/config.toml"))
    candidates.append(Path("C:/Users/Zero/.codex/config.toml"))
    unique: list[Path] = []
    for path in candidates:
        if path not in unique:
            unique.append(path)
    return unique


def _candidate_claude_configs(repo_root: Path) -> list[Path]:
    return [
        repo_root / ".mcp.json",
        Path.home() / ".claude" / "mcp.json",
    ]


def _candidate_gemini_configs() -> list[Path]:
    return [
        Path.home() / ".gemini" / "settings.json",
    ]


def _candidate_opencode_configs() -> list[Path]:
    return [
        Path.home() / ".opencode" / "config.json",
    ]


def check_codex_config() -> dict[str, Any]:
    readable = [path for path in _candidate_codex_configs() if path.exists()]
    if not readable:
        return check("codex_config", True, "skipped: no readable Codex config")

    details: list[str] = []
    ok_any = False
    for path in readable:
        text = path.read_text(encoding="utf-8", errors="replace")
        block_match = re.search(
            r"(?ms)^\[mcp_servers\.local-rag-core\]\s*(.*?)(?=^\[|\Z)",
            text,
        )
        if not block_match:
            details.append(f"{path}: missing local-rag-core")
            continue
        block = block_match.group(1)
        has_command = "local_rag_core.interfaces.mcp_server" in block
        has_cwd = "local-rag-core" in block and "cwd" in block
        has_timeouts = "startup_timeout_sec" in block and "tool_timeout_sec" in block
        ok = has_command and has_cwd and has_timeouts
        ok_any = ok_any or ok
        details.append(
            f"{path}: command={has_command} cwd={has_cwd} timeouts={has_timeouts}"
        )
    return check("codex_config", ok_any, "; ".join(details))


def check_claude_config(repo_root: Path) -> dict[str, Any]:
    return _check_json_mcp_config("claude_config", _candidate_claude_configs(repo_root))


def check_gemini_config() -> dict[str, Any]:
    return _check_json_mcp_config("gemini_config", _candidate_gemini_configs())


def check_opencode_config() -> dict[str, Any]:
    return _check_json_mcp_config("opencode_config", _candidate_opencode_configs())


def check_eval(repo_root: Path) -> dict[str, Any]:
    report = run_eval(repo_root, exclude_packs={"docs_test_pack", "sys6_pack"})
    summary = report["summary"]
    ok = (
        summary["top1_accuracy"] == 1.0
        and summary["top3_recall"] == 1.0
        and summary["source_type_accuracy"] == 1.0
    )
    detail = (
        f"queries={summary['total_queries']} top1={summary['top1_accuracy']:.2%} "
        f"top3={summary['top3_recall']:.2%} source_type={summary['source_type_accuracy']:.2%} "
        f"warmup_ms={summary.get('warmup_latency_ms', 0.0)} "
        f"avg_latency_ms={summary['avg_latency_ms']}"
    )
    return check("fixed_eval", ok, detail)


def print_results(results: list[dict[str, Any]]) -> None:
    for result in results:
        prefix = "PASS" if result["ok"] else "FAIL"
        print(f"[{prefix}] {result['name']}: {result['detail']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run operational smoke checks")
    parser.add_argument(
        "--skip-eval",
        action="store_true",
        help="Skip fixed retrieval eval for faster config-only checks.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON instead of text.",
    )
    args = parser.parse_args()

    results = [
        check_strict_readiness(),
        check_health(),
        check_packs(),
        check_mcp_tools(),
        check_mcp_stdio_launch(REPO_ROOT),
        check_http_read_endpoints(),
        check_codex_config(),
        check_claude_config(REPO_ROOT),
        check_gemini_config(),
        check_opencode_config(),
    ]
    if not args.skip_eval:
        results.append(check_eval(REPO_ROOT))

    if args.json:
        print(json.dumps({"results": results}, indent=2, ensure_ascii=False))
    else:
        print_results(results)

    return 0 if all(result["ok"] for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())

