from pathlib import Path

from typer.testing import CliRunner

import local_rag_core.interfaces.cli as cli
from local_rag_core.db.sqlite import db_session
from local_rag_core.diagnostics import get_system_status
from local_rag_core.packs.manager import PackManager


def test_system_status_includes_operational_counts(temp_db_path: Path, temp_dir: Path) -> None:
    doc_path = temp_dir / "diag_doc.md"
    doc_path.write_text("# Diagnostics\n\nOperational source type counts.", encoding="utf-8")

    manager = PackManager(temp_db_path)
    manager.ingest_path(doc_path, pack_id="diag_pack", source_type="pack")
    manager.registry.disable_pack("diag_pack")

    status = get_system_status(temp_db_path)

    assert status["registered_packs"] == 1
    assert status["indexed_chunks"] >= 1
    assert status["disabled_packs"] == 1
    assert status["pack_status_counts"] == {"disabled": 1}
    assert status["pack_source_type_counts"] == {"pack": 1}
    assert status["chunk_source_type_counts"]["pack"] >= 1
    assert status["latest_pack_update"] is not None
    assert status["latest_chunk_created"] is not None
    assert status["latest_audit_action"] == "disable_pack"
    assert status["latest_audit_target"] == "diag_pack"
    assert status["latest_audit_at"] is not None


def test_cli_health_prints_operational_counts(temp_db_path: Path, monkeypatch) -> None:
    with db_session(temp_db_path) as conn:
        conn.execute(
            """
            INSERT INTO packs (
                pack_id, name, source_type, status, path, created_at, updated_at
            ) VALUES (
                'disabled_pack', 'Disabled Pack', 'pack', 'disabled',
                'C:/tmp/disabled_pack', '2026-01-01T00:00:00',
                '2026-01-02T00:00:00'
            )
            """
        )

    monkeypatch.setattr(cli, "DB_PATH", temp_db_path)
    result = CliRunner().invoke(cli.app, ["health"])

    assert result.exit_code == 0
    assert "Disabled packs: 1" in result.stdout
    assert 'Pack status counts: {"disabled": 1}' in result.stdout
    assert 'Pack source type counts: {"pack": 1}' in result.stdout
