"""Offline frozen-report structural comparison; no provider or network calls."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from .matrix_eval import score_task
from reposcout.reflection import reflect
from reposcout.collaboration import run_collaborative_review

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evals/results/engines-2026-10-28-full/results.json"
CASES = ROOT / "evals/multi-repo-cases.json"
SCOPE = "Offline reuse of frozen 24-run results; no new model calls, not a statistical benchmark"


def evaluate():
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    by_id = {c["id"]: c for c in cases}
    frozen = json.loads(RESULTS.read_text(encoding="utf-8"))["rows"]
    rows = []
    seen = set()
    for item in frozen:
        key = (item["id"], item["engine"])
        if key in seen:
            raise ValueError("Duplicate frozen run")
        seen.add(key)
        case = by_id[item["id"]]
        # The inference-side metadata deliberately excludes labels and source annotations.
        blind_cases = [{k: case[k] for k in ("id", "repository", "requirement")}]
        report = deepcopy(item["report"])
        report["request"] = deepcopy(item["request"])
        repo, = item["request"]["repositories"]
        req, = item["request"]["requirements"]
        if repo != "fixture/" + case["id"] or req["text"] != case["requirement"]:
            raise ValueError("Frozen request does not match case")
        # Labels are used ONLY by the scoring adapter, never by review or revision.
        task = {"id": item["id"], "candidates": [repo], "requirements": [req],
                "labels": [{"repository": repo, "requirement_id": req["id"],
                            "status": case["expected"], "evidence_case_id": case["id"]}]}
        reflection = reflect(report, blind_cases)
        review = run_collaborative_review(report, blind_cases)
        for group in ("baseline", "reflection", "reflection+verifier"):
            output = review["final_report"] if group == "reflection+verifier" else report
            score = score_task(task, output, by_id)
            rows.append({"id": item["id"], "engine": item["engine"], "group": group,
                "gaps_detected": None if group == "baseline" else len(reflection["gaps"]),
                "gaps_resolved": 0, "cells_revised": 0, "false_positive_gaps": 0,
                "unknown_cells_before": sum(a["status"] == "unknown" for a in report["assessments"]),
                "unknown_cells_after": sum(a["status"] == "unknown" for a in output["assessments"]),
                "strict_grounded_cells": score["strict_grounded_cells"],
                "offline": True, "model_requests": 0, "tokens": 0, "independent_model": False,
                "historical_tokens": item.get("tokens"), "historical_model_requests": item.get("model_requests"),
                "gaps": reflection["gaps"] if group != "baseline" else [],
                "review": review if group == "reflection+verifier" else None})
    if len(frozen) != 24 or len(seen) != 24 or len({i[0] for i in seen}) != 12:
        raise ValueError("Expected 12 tasks and 24 unique frozen runs")
    summary = []
    for engine in sorted({r["engine"] for r in rows}):
        for group in ("baseline", "reflection", "reflection+verifier"):
            selected = [r for r in rows if r["engine"] == engine and r["group"] == group]
            summary.append({"engine": engine, "group": group, "count": len(selected),
                            **{k: (None if k == "gaps_detected" and group == "baseline" else sum(r[k] or 0 for r in selected))
                               for k in ("gaps_detected", "gaps_resolved", "cells_revised", "false_positive_gaps",
                                         "unknown_cells_before", "unknown_cells_after", "strict_grounded_cells")}})
    paths = [RESULTS, CASES, ROOT / "evals/matrix_eval.py", Path(__file__),
             ROOT / "reposcout/reflection.py", ROOT / "reposcout/verifier.py", ROOT / "reposcout/collaboration.py"]
    return {"schema_version": 1, "scope": SCOPE, "model_requests": 0, "tokens": 0,
            "hashes": {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest() for p in paths},
            "summary": summary, "rows": rows, "limitations": [
                "Rule-based structure checks, not LLM self-critique or independent model verification.",
                "No automatic factual changes: zero resolved gaps is a valid outcome.",
                "Default verifier rechecks the same structural rules; it cannot validate semantic false positives.",
                "Baseline gaps_detected is null (not measured), not evidence of zero defects.",
                "Existing matrix_eval.py is an uncommitted local dependency; include/review it before publishing.",
                "Exact accepted-quote scoring is a proxy; labels have no independent review.",
                "No new model calls; historical costs are separate from offline processing."]}


def markdown(result):
    lines = ["# Offline reflection comparison", "", SCOPE, "", "| Engine | Group | Runs | Gaps | Resolved | Strict grounded |", "|---|---|---:|---:|---:|---:|"]
    for r in result["summary"]:
        lines.append(f"| {r['engine']} | {r['group']} | {r['count']} | {r['gaps_detected']} | {r['gaps_resolved']} | {r['strict_grounded_cells']} |")
    lines += ["", "## Per-run details", "", "| Task | Engine | Group | Gaps | Revised | Unknown before/after | Grounded |", "|---|---|---|---:|---:|---|---:|"]
    for r in result["rows"]:
        lines.append(f"| {r['id']} | {r['engine']} | {r['group']} | {r['gaps_detected']} | {r['cells_revised']} | {r['unknown_cells_before']}/{r['unknown_cells_after']} | {r['strict_grounded_cells']} |")
    lines += ["", "## Limitations", "", *["- " + s for s in result["limitations"]]]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "evals/results/reflection-ab-2026-11-26.json")
    args = parser.parse_args()
    md = args.output.with_suffix(".md")
    if args.output.exists() or md.exists():
        parser.error("Output exists; use --output with a new run ID")
    result = evaluate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    md.write_text(markdown(result), encoding="utf-8")
    print(json.dumps({"scope": SCOPE, "summary": result["summary"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
