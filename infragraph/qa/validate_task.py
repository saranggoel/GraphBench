"""Lightweight QA heuristics for generated tasks."""

from __future__ import annotations

from dataclasses import dataclass, field

from infragraph.constraints import evaluate_constraints
from infragraph.task_types import Task


@dataclass
class ValidationResult:
    ok: bool
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"ok": self.ok, "reasons": self.reasons}


def _artifact_text_blob(task: Task) -> str:
    parts: list[str] = []
    for a in task.artifacts:
        parts.append(str(a.get("payload", "")))
        parts.append(a.get("title", ""))
    return "\n".join(parts).lower()


def validate_task_heuristic(task: Task) -> ValidationResult:
    reasons: list[str] = []

    gold = task.gold_graph
    cr = evaluate_constraints(gold, task.constraints)
    if not cr.passed:
        reasons.append(f"gold graph violates constraints: {cr.violations[:5]}")

    edge_count = len(list(gold.edges()))
    if edge_count < 4:
        reasons.append("gold graph too small / trivial")

    kinds = {a.get("kind") for a in task.artifacts}
    if len(kinds) < 2:
        reasons.append("need artifacts from at least two kinds for multi-source reconciliation")

    blob = _artifact_text_blob(task)
    missing = 0
    for e in gold.edges():
        if e.src.lower() not in blob and e.dst.lower() not in blob:
            missing += 1
    if edge_count and missing / edge_count > 0.34:
        reasons.append("artifact text may not cover enough gold edges to be solvable")

    ok = len(reasons) == 0
    return ValidationResult(ok=ok, reasons=reasons)
