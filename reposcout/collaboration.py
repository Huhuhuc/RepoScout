"""Minimal two-role protocol, not an AutoGen/CrewAI/MetaGPT integration."""
from copy import deepcopy
from dataclasses import dataclass, asdict
from time import monotonic
from .reflection import reflect
from .verifier import verify


@dataclass(frozen=True)
class AgentMessage:
    sender: str
    recipient: str
    kind: str
    payload: dict
    round: int


def run_collaborative_review(report, cases, *, max_rounds=2, verifier=None, max_actions=24):
    if type(max_rounds) is not int or not 1 <= max_rounds <= 20:
        raise ValueError("max_rounds must be an integer in 1..20")
    if type(max_actions) is not int or max_actions < 0:
        raise ValueError("max_actions must be a non-negative integer")
    start = monotonic()
    current = deepcopy(report)
    messages, budgets = [], []
    previous, reason, used, actions = None, "max_rounds", 0, 0
    gaps = reflect(current, cases)["gaps"]
    for turn in range(1, max_rounds + 1):
        if not gaps:
            reason = "no_gaps"
            break
        if actions >= max_actions:
            reason = "budget_exhausted"
            break
        used = turn
        tick = monotonic()
        plan = deepcopy(gaps[:max_actions-actions])
        actions += len(plan)
        messages.append(asdict(AgentMessage("planner", "verifier", "delegation", {"gaps": plan}, turn)))
        result = verify(current, reviewer=verifier)
        messages.append(asdict(AgentMessage("verifier", "planner", "result", {
            "verdicts": result.verdicts, "independent_model": False, "method": result.method,
            "status": result.status, "revision_policy": "No automatic factual revision without new supporting evidence"}, turn)))
        budgets.append({"round": turn, "offline": True, "model_requests": 0, "tokens": 0,
                        "actions": len(plan), "elapsed_ms": (monotonic()-tick)*1000})
        signature = [(tuple(g["cell"]), g["kind"], g["reason"]) for g in gaps]
        if previous == signature:
            reason = "no_progress"
            break
        previous = signature
    return {"messages": messages, "final_report": current, "rounds_used": used,
            "terminated_reason": reason, "gaps_resolved": 0, "gaps_remaining": gaps,
            "cells_revised": 0, "false_positive_gaps": 0,
            "objections": [v for m in messages for v in m["payload"].get("verdicts", [])
                           if v.get("verdict") == "objection"],
            "budget": {"offline": True, "model_requests": 0, "tokens": 0, "actions": actions,
                       "max_actions": max_actions, "elapsed_ms": (monotonic()-start)*1000, "rounds": budgets}}
