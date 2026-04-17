"""Scoring predicted graphs against gold graphs and constraints."""

from __future__ import annotations

from dataclasses import dataclass

from infragraph.constraints import Constraint, evaluate_constraints
from infragraph.graph import EdgeType, ServiceGraph


@dataclass
class EdgeMetrics:
    precision: float
    recall: float
    f1: float
    tp: int
    fp: int
    fn: int


def edge_metrics(predicted: ServiceGraph, gold: ServiceGraph) -> EdgeMetrics:
    p_edges = predicted.edge_set()
    g_edges = gold.edge_set()
    tp = len(p_edges & g_edges)
    fp = len(p_edges - g_edges)
    fn = len(g_edges - p_edges)
    prec = tp / (tp + fp) if (tp + fp) else 1.0
    rec = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return EdgeMetrics(precision=prec, recall=rec, f1=f1, tp=tp, fp=fp, fn=fn)


def illegal_edges(predicted: ServiceGraph, allowed_node_ids: set[str], allowed_edge_types: set[EdgeType]) -> list[str]:
    """Edges referencing unknown nodes or disallowed types (soft structural penalty)."""
    issues: list[str] = []
    for e in predicted.edges():
        if e.src not in allowed_node_ids or e.dst not in allowed_node_ids:
            issues.append(f"edge references unknown endpoint: {e.src} -> {e.dst}")
        if e.edge_type not in allowed_edge_types:
            issues.append(f"disallowed edge type {e.edge_type.value}")
    return issues


@dataclass
class EvalReport:
    success: bool
    exact_match: bool
    edge_precision: float
    edge_recall: float
    edge_f1: float
    constraints_passed: bool
    violated_constraints: list[str]
    illegal_edge_count: int
    edit_count: int
    reward: float
    details: dict


def evaluate_prediction(
    predicted: ServiceGraph,
    gold: ServiceGraph,
    constraints: list[Constraint],
    edit_count: int,
    *,
    allowed_node_ids: set[str] | None = None,
    churn_penalty_per_edit: float = 0.002,
    illegal_edge_penalty: float = 0.05,
    w_f1: float = 0.55,
    w_constraints: float = 0.4,
    exact_match_bonus: float = 0.15,
) -> EvalReport:
    em = edge_metrics(predicted, gold)
    cr = evaluate_constraints(predicted, constraints)
    node_ids = allowed_node_ids or set(gold.node_ids()) | set(predicted.node_ids())
    illegal = illegal_edges(predicted, node_ids, set(EdgeType))
    illegal_count = len(illegal)

    constraint_score = 1.0 if cr.passed else 0.0
    base = w_f1 * em.f1 + w_constraints * constraint_score
    reward = base - churn_penalty_per_edit * max(0, edit_count) - illegal_edge_penalty * illegal_count
    exact = predicted.edge_set() == gold.edge_set() and set(predicted.node_ids()) == set(gold.node_ids())
    if exact and cr.passed:
        reward += exact_match_bonus
    reward = max(0.0, min(1.5, reward))

    success = exact and cr.passed and illegal_count == 0

    return EvalReport(
        success=success,
        exact_match=exact,
        edge_precision=em.precision,
        edge_recall=em.recall,
        edge_f1=em.f1,
        constraints_passed=cr.passed,
        violated_constraints=cr.violations,
        illegal_edge_count=illegal_count,
        edit_count=edit_count,
        reward=reward,
        details={
            "edge_tp": em.tp,
            "edge_fp": em.fp,
            "edge_fn": em.fn,
            "illegal_edges": illegal,
            "constraint_summary": cr.summary,
        },
    )
