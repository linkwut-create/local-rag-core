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

def test_strict_readiness_passes_with_real_backends(temp_db_path):
    """strict_ready is True when all backends are non-fallback."""
    from local_rag_core.diagnostics import get_system_status
    status = get_system_status(temp_db_path)
    assert status["strict_ready"] is True
    assert status["strict_failures"] == []


def test_strict_readiness_fails_with_mock_embedding(temp_db_path, monkeypatch):
    """strict_ready is False when embedding is mock."""
    import local_rag_core.diagnostics as diag
    original = diag._check_embedding_backend

    def mock_embedding_diag():
        d = original()
        d["active_backend"] = "mock"
        d["fallback_active"] = True
        d["fallback_reason"] = "mock_forced"
        return d

    monkeypatch.setattr(diag, "_check_embedding_backend", mock_embedding_diag)
    status = diag.get_system_status(temp_db_path)
    assert status["strict_ready"] is False
    assert any("embedding" in f for f in status["strict_failures"])


def test_strict_readiness_fails_with_mock_reranker(temp_db_path, monkeypatch):
    """strict_ready is False when reranker is mock."""
    import local_rag_core.diagnostics as diag

    def mock_reranker_diag():
        return {
            "configured_backend": "bge-reranker", "dependency_available": False,
            "model_cached": False, "model_loadable": False,
            "active_backend": "mock", "fallback_active": True,
            "fallback_reason": "sentence_transformers_not_installed",
        }

    monkeypatch.setattr(diag, "_check_reranker_backend", mock_reranker_diag)
    status = diag.get_system_status(temp_db_path)
    assert status["strict_ready"] is False
    assert any("reranker" in f for f in status["strict_failures"])


def test_fallback_reason_is_reported(temp_db_path, monkeypatch):
    """fallback_reason is present in strict_failures."""
    import local_rag_core.diagnostics as diag

    def mock_vec_diag():
        return {
            "configured_backend": "zvec", "dependency_available": False,
            "collection_openable": False, "active_backend": "simple_flat",
            "fallback_active": True, "fallback_reason": "zvec_not_installed",
        }

    monkeypatch.setattr(diag, "_check_vector_backend", mock_vec_diag)
    status = diag.get_system_status(temp_db_path)
    failures = status["strict_failures"]
    assert any("zvec_not_installed" in f for f in failures)


def test_cli_health_strict_exits_nonzero_on_failure(temp_db_path, monkeypatch):
    """CLI health --strict exits 1 when strict readiness fails."""
    from typer.testing import CliRunner

    import local_rag_core.diagnostics as diag
    import local_rag_core.interfaces.cli as cli_mod

    monkeypatch.setattr(cli_mod, "DB_PATH", temp_db_path)

    def mock_vec_diag():
        return {
            "configured_backend": "zvec", "dependency_available": False,
            "collection_openable": False, "active_backend": "simple_flat",
            "fallback_active": True, "fallback_reason": "zvec_not_installed",
        }

    monkeypatch.setattr(diag, "_check_vector_backend", mock_vec_diag)
    result = CliRunner().invoke(cli_mod.app, ["health", "--strict"])
    assert result.exit_code == 1


def test_cli_health_strict_passes_with_real_backends(temp_db_path, monkeypatch):
    """CLI health --strict exits 0 when all backends are real."""
    from typer.testing import CliRunner

    import local_rag_core.interfaces.cli as cli_mod
    monkeypatch.setattr(cli_mod, "DB_PATH", temp_db_path)
    result = CliRunner().invoke(cli_mod.app, ["health", "--strict"])
    assert result.exit_code == 0
    assert "Strict ready: True" in result.stdout or "All strict checks passed" in result.stdout

