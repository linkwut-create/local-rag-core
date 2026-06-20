import json

from scripts import run_eval


class FakeHit:
    pack_id = "expected_pack"
    source_type = "pack"


class FakeRetriever:
    def __init__(self):
        self.calls = []

    def search(self, **kwargs):
        self.calls.append(kwargs)
        return [FakeHit()]


def test_run_eval_warmup_is_reported(temp_dir, monkeypatch):
    (temp_dir / "eval_queries.json").write_text(
        json.dumps(
            [
                {
                    "id": "q1",
                    "query": "test query",
                    "mode": "hybrid",
                    "expected_top1_pack": "expected_pack",
                    "expected_top3_packs": ["expected_pack"],
                }
            ]
        ),
        encoding="utf-8",
    )

    retrievers = []

    def fake_retriever_service():
        retriever = FakeRetriever()
        retrievers.append(retriever)
        return retriever

    monkeypatch.setattr(run_eval, "RetrieverService", fake_retriever_service)

    report = run_eval.run_eval(temp_dir)

    assert report["summary"]["warmup"] is True
    assert report["summary"]["warmup_latency_ms"] >= 0
    assert report["summary"]["top1_accuracy"] == 1.0
    assert len(retrievers[0].calls) == 2


def test_run_eval_can_measure_without_warmup(temp_dir, monkeypatch):
    (temp_dir / "eval_queries.json").write_text(
        json.dumps(
            [
                {
                    "id": "q1",
                    "query": "test query",
                    "expected_top1_pack": "expected_pack",
                    "expected_top3_packs": ["expected_pack"],
                }
            ]
        ),
        encoding="utf-8",
    )

    retrievers = []

    def fake_retriever_service():
        retriever = FakeRetriever()
        retrievers.append(retriever)
        return retriever

    monkeypatch.setattr(run_eval, "RetrieverService", fake_retriever_service)

    report = run_eval.run_eval(temp_dir, warmup=False)

    assert report["summary"]["warmup"] is False
    assert report["summary"]["warmup_latency_ms"] == 0.0
    assert len(retrievers[0].calls) == 1
