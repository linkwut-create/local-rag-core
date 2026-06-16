#!/usr/bin/env python3
"""Run the fixed eval query set against the local knowledge base.

Usage:
    python scripts/run_eval.py [--output report.json]

The query list is loaded from `eval_queries.json` in the repository root.
Each query is executed in hybrid mode (or the mode specified in the query) and
results are checked against expected top-1 / top-3 packs.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from local_rag_core.retrieve.hybrid import RetrieverService


def load_queries(repo_root: Path) -> list[dict]:
    path = repo_root / "eval_queries.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def run_eval(
    repo_root: Path,
    output: Path | None = None,
    exclude_packs: set[str] | None = None,
) -> dict:
    queries = load_queries(repo_root)
    retriever = RetrieverService()
    exclude_packs = exclude_packs or set()

    results: list[dict] = []
    top1_hits = 0
    top3_hits = 0
    total_latency = 0.0

    for q in queries:
        query = q["query"]
        mode = q.get("mode", "hybrid")
        scope_packs = q.get("scope_packs")
        expected_top1 = q.get("expected_top1_pack")
        expected_top3 = set(q.get("expected_top3_packs", []))

        start = time.perf_counter()
        raw_hits = retriever.search(
            query=query,
            mode=mode,
            limit=8,
            scope_private=True,
            scope_packs=scope_packs,
            rerank="none",
        )
        latency = time.perf_counter() - start
        total_latency += latency

        hits = [h for h in raw_hits if h.pack_id not in exclude_packs]

        top1_pack = hits[0].pack_id if hits else None
        top3_packs = {r.pack_id for r in hits[:3]}

        top1_ok = expected_top1 is None or top1_pack == expected_top1
        top3_ok = not expected_top3 or bool(expected_top3 & top3_packs)

        if top1_ok:
            top1_hits += 1
        if top3_ok:
            top3_hits += 1

        results.append(
            {
                "id": q["id"],
                "query": query,
                "mode": mode,
                "scope_packs": scope_packs,
                "excluded_packs": sorted(exclude_packs),
                "latency_ms": round(latency * 1000, 2),
                "top1_pack": top1_pack,
                "top1_expected": expected_top1,
                "top1_ok": top1_ok,
                "top3_packs": sorted(top3_packs),
                "top3_expected": sorted(expected_top3),
                "top3_ok": top3_ok,
                "result_count": len(hits),
                "notes": q.get("notes", ""),
            }
        )

    summary = {
        "total_queries": len(queries),
        "top1_accuracy": round(top1_hits / len(queries), 4) if queries else 0.0,
        "top3_recall": round(top3_hits / len(queries), 4) if queries else 0.0,
        "avg_latency_ms": round(total_latency / len(queries) * 1000, 2) if queries else 0.0,
    }

    report = {"summary": summary, "results": results}

    if output:
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Report written to: {output}")

    return report


def print_report(report: dict) -> None:
    summary = report["summary"]
    print(f"Total queries : {summary['total_queries']}")
    print(f"Top-1 accuracy: {summary['top1_accuracy']:.2%}")
    print(f"Top-3 recall  : {summary['top3_recall']:.2%}")
    print(f"Avg latency   : {summary['avg_latency_ms']:.1f} ms")
    print()
    for r in report["results"]:
        status = "PASS" if (r["top1_ok"] and r["top3_ok"]) else "FAIL"
        print(
            f"[{status}] {r['id']}: {r['query'][:50]}... "
            f"top1={r['top1_pack']} (expected {r['top1_expected']}) "
            f"latency={r['latency_ms']:.1f}ms"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run local-rag-core eval queries")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional JSON file to write the full report",
    )
    parser.add_argument(
        "--exclude-packs",
        type=str,
        default="docs_test_pack,sys6_pack",
        help="Comma-separated pack IDs to exclude from scoring (default: docs_test_pack,sys6_pack)",
    )
    args = parser.parse_args()

    exclude_packs = {p.strip() for p in args.exclude_packs.split(",") if p.strip()}

    repo_root = Path(__file__).resolve().parent.parent
    report = run_eval(repo_root, output=args.output, exclude_packs=exclude_packs)
    print_report(report)


if __name__ == "__main__":
    main()
