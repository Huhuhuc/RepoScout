"""Rule-based self-reflection, not LLM self-critique."""
from copy import deepcopy


def reflect(report: dict, cases: list[dict], *, round=1, unknown_threshold=0.5) -> dict:
    if type(round) is not int or round < 1:
        raise ValueError("round must be a positive integer")
    if isinstance(unknown_threshold, bool) or not 0 <= unknown_threshold <= 1:
        raise ValueError("unknown_threshold must be between 0 and 1")
    requirements = report.get("requirements", [])
    # Ambiguous identities must not silently overwrite entries during indexing.
    for collection, keys in ((requirements, ("id",)),
                             (report.get("assessments", []), ("repository", "requirement_id")),
                             (report.get("evidence", []), ("id",)),
                             (report.get("sources", []), ("id",))):
        identities = []
        for item in collection:
            identity = tuple(item.get(key) for key in keys)
            if any(not isinstance(value, str) or not value.strip() for value in identity):
                raise ValueError("Missing or invalid report identity")
            if identity in identities:
                raise ValueError("Duplicate report identity")
            identities.append(identity)
    for assessment in report.get("assessments", []):
        if assessment.get("status") not in {"supported", "unsupported", "unknown", "conflict"}:
            raise ValueError("Invalid assessment status")
        refs = assessment.get("evidence_ids", [])
        if not isinstance(refs, list) or any(not isinstance(ref, str) or not ref for ref in refs):
            raise ValueError("Invalid evidence references")
    candidates = report.get("request", {}).get("repositories")
    if candidates is None:
        candidates = sorted({a["repository"] for a in report.get("assessments", [])}
                            | {s["repository"] for s in report.get("sources", [])})
    assessments = {(a["repository"], a["requirement_id"]): a for a in report.get("assessments", [])}
    evidence = {e["id"]: e for e in report.get("evidence", [])}
    sources = {s["id"]: s for s in report.get("sources", [])}
    gaps = []

    def add(repo, req, kind, reason, action):
        case_ids = [c["id"] for c in cases if
                    repo in (c["repository"], "fixture/" + c["id"])
                    and c["requirement"] == req["text"]]
        gaps.append({"cell": [repo, req["id"]], "case_ids": case_ids,
                     "kind": kind, "reason": reason, "action": action})

    for repo in candidates:
        for req in requirements:
            a = assessments.get((repo, req["id"]))
            if a is None:
                add(repo, req, "missing_cell", "Candidate-condition cell is missing", "Review the missing cell")
                continue
            refs = a.get("evidence_ids", [])
            if a["status"] != "unknown" and not refs:
                add(repo, req, "missing_evidence", "Determinate claim has no references", "Retrieve supporting evidence")
            if a["status"] == "unsupported" and a.get("evidence_basis") != "explicit_statement":
                add(repo, req, "unsupported_basis", "Absence is not explicit non-support", "Find an explicit statement")
            if a["status"] == "conflict" and len(set(refs)) < 2:
                add(repo, req, "conflict_evidence", "Conflict needs at least two distinct references", "Inspect conflicting sources")
            for ref in refs:
                e = evidence.get(ref, {})
                source = sources.get(e.get("source_id"), {})
                if (not e.get("quote") or e["quote"] not in source.get("text", "")
                        or source.get("repository") != repo or e.get("requirement_id") != req["id"]):
                    add(repo, req, "invalid_reference", "Reference is missing, misattributed or not an exact quote: " + ref,
                        "Inspect original evidence; do not infer new facts")
            unknown = sum(assessments.get((repo, r["id"]), {}).get("status") == "unknown" for r in requirements)
            if a["status"] == "unknown" and unknown / max(1, len(requirements)) > unknown_threshold:
                add(repo, req, "unknown_ratio", "Candidate unknown ratio exceeds threshold", "Collect additional evidence in a future online run")
    return {"gaps": gaps, "suggestions": deepcopy(gaps), "confidence": None,
            "confidence_scope": "Structural rules only; no semantic probability",
            "round": round, "terminated_reason": "gaps_found" if gaps else "no_gaps"}
