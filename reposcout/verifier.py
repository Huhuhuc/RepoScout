"""Rule or same-provider prompt review, never independent-model fact verification."""
from copy import deepcopy
from dataclasses import dataclass, field
from .reflection import reflect

INDEPENDENT_MODEL = False


@dataclass(frozen=True)
class VerificationResult:
    verdicts: list[dict]
    independent_model: bool = field(default=False, init=False)
    method: str = "rule_based"
    status: str = "completed"


def verify(report: dict, *, reviewer=None, runtime=None, service=None, allow_model=False) -> VerificationResult:
    if (runtime is None) != (service is None):
        raise ValueError("runtime and service must be supplied together")
    if reviewer is not None and (allow_model or runtime is not None):
        raise ValueError("reviewer and model path are mutually exclusive")
    if runtime is not None and not allow_model:
        raise ValueError("Model review requires explicit allow_model=True")
    if allow_model:
        if runtime is None:
            raise ValueError("Model review requires runtime and service")
        from .semantic_review import review_report
        reviewed = review_report(runtime, service, deepcopy(report)).get("semantic_review", {})
        return VerificationResult(deepcopy(reviewed.get("verdicts", [])),
                                  method="same_model_separate_prompt", status=reviewed.get("status", "skipped"))
    if reviewer is not None:
        result = reviewer(deepcopy(report))
        if not isinstance(result, VerificationResult):
            raise ValueError("reviewer must return VerificationResult")
        return VerificationResult(deepcopy(result.verdicts), method="injected_reviewer", status=result.status)
    gaps = reflect(report, [])['gaps']
    return VerificationResult([{"cell": g["cell"], "kind": g["kind"],
                                "verdict": "structural_gap_confirmed", "reason": g["reason"]} for g in gaps])
