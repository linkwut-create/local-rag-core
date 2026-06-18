import importlib.util
import json
from pathlib import Path

OPS_VERIFY_PATH = Path(__file__).resolve().parent.parent / "scripts" / "ops_verify.py"
spec = importlib.util.spec_from_file_location("ops_verify", OPS_VERIFY_PATH)
assert spec is not None
ops_verify = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(ops_verify)


def test_validate_mcp_entry_accepts_absolute_python_exe() -> None:
    ok, detail = ops_verify._validate_mcp_entry(
        {
            "command": r"C:\Users\Zero\AppData\Local\venv\Scripts\python.exe",
            "args": ["-m", "local_rag_core.interfaces.mcp_server"],
            "cwd": r"C:\Users\Zero\local-rag-core",
        }
    )

    assert ok, detail


def test_mcp_line_serializes_newline_delimited_json() -> None:
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}

    line = ops_verify._mcp_line(payload)

    assert line.endswith(b"\n")
    assert json.loads(line.decode()) == payload
