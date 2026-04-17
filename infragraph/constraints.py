"""Operational and architectural constraints on service graphs."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from typing import Callable

from infragraph.graph import Edge, EdgeType, NodeType, ServiceGraph


@dataclass
class ConstraintResult:
    passed: bool
    violations: list[str]
    summary: dict[str, int]

    @staticmethod
    def merge(results: list["ConstraintResult"]) -> "ConstraintResult":
        all_v: list[str] = []
        counts = {"total": 0, "failed": 0}
        for r in results:
            counts["total"] += r.summary.get("total", 0) or len([1 for _ in r.violations])
            if not r.passed:
                counts["failed"] += len(r.violations)
            all_v.extend(r.violations)
        return ConstraintResult(passed=len(all_v) == 0, violations=all_v, summary=counts)


class Constraint(ABC):
    """Single evaluable rule."""

    def __init__(self, constraint_id: str, category: str, description: str) -> None:
        self.constraint_id = constraint_id
        self.category = category
        self.description = description

    @abstractmethod
    def evaluate(self, graph: ServiceGraph) -> list[str]:
        """Return violation messages; empty means satisfied."""

    def to_dict(self) -> dict:
        return {
            "constraint_id": self.constraint_id,
            "category": self.category,
            "description": self.description,
        }


def _node_type(graph: ServiceGraph, node_id: str) -> NodeType | None:
    n = graph.get_node(node_id)
    return n.node_type if n else None


def _has_edge(graph: ServiceGraph, src: str, dst: str, et: EdgeType | None = None) -> bool:
    return graph.has_edge(src, dst, et)


def _reachable_from(graph: ServiceGraph, starts: list[str], *, undirected: bool = True) -> set[str]:
    """Traverse edges; default undirected so queue/worker bridges stay connected."""
    seen: set[str] = set()
    q: deque[str] = deque()
    for s in starts:
        if graph.has_node(s):
            q.append(s)
            seen.add(s)
    while q:
        cur = q.popleft()
        for e in graph.neighbors_out(cur):
            if e.dst not in seen:
                seen.add(e.dst)
                q.append(e.dst)
        if undirected:
            for e in graph.neighbors_in(cur):
                if e.src not in seen:
                    seen.add(e.src)
                    q.append(e.src)
    return seen


class TypeConstraint(Constraint):
    """Structural type rules."""

    def __init__(self, constraint_id: str, description: str, check_fn: Callable[[ServiceGraph], list[str]]) -> None:
        super().__init__(constraint_id, "type", description)
        self._check_fn = check_fn

    def evaluate(self, graph: ServiceGraph) -> list[str]:
        return self._check_fn(graph)


class PolicyConstraint(Constraint):
    """Explicit access / org policy rules."""

    def __init__(self, constraint_id: str, description: str, check_fn: Callable[[ServiceGraph], list[str]]) -> None:
        super().__init__(constraint_id, "policy", description)
        self._check_fn = check_fn

    def evaluate(self, graph: ServiceGraph) -> list[str]:
        return self._check_fn(graph)


class TopologyConstraint(Constraint):
    """Connectivity and forbidden direct links."""

    def __init__(self, constraint_id: str, description: str, check_fn: Callable[[ServiceGraph], list[str]]) -> None:
        super().__init__(constraint_id, "topology", description)
        self._check_fn = check_fn

    def evaluate(self, graph: ServiceGraph) -> list[str]:
        return self._check_fn(graph)


class PathConstraint(Constraint):
    """Non-local dependency patterns."""

    def __init__(self, constraint_id: str, description: str, check_fn: Callable[[ServiceGraph], list[str]]) -> None:
        super().__init__(constraint_id, "path", description)
        self._check_fn = check_fn

    def evaluate(self, graph: ServiceGraph) -> list[str]:
        return self._check_fn(graph)


# --- factory helpers for common patterns ---


def no_queue_calls_service() -> TypeConstraint:
    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        for e in graph.edges():
            if e.edge_type != EdgeType.CALLS:
                continue
            st, dt = _node_type(graph, e.src), _node_type(graph, e.dst)
            if st == NodeType.QUEUE and dt == NodeType.SERVICE:
                bad.append(f"queue {e.src} cannot call service {e.dst}")
        return bad

    return TypeConstraint("type_no_queue_calls_service", "Queues must not place outbound calls to services.", check)


def only_service_worker_publish_to_queue() -> TypeConstraint:
    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        for e in graph.edges():
            if e.edge_type != EdgeType.PUBLISHES_TO:
                continue
            st = _node_type(graph, e.src)
            dt = _node_type(graph, e.dst)
            if dt != NodeType.QUEUE:
                continue
            if st not in (NodeType.SERVICE, NodeType.WORKER):
                bad.append(f"only services/workers may publish to queues; got {e.src} ({st}) -> {e.dst}")
        return bad

    return TypeConstraint("type_publish_to_queue_actor", "Only services or workers may publish to queues.", check)


def databases_do_not_call() -> TypeConstraint:
    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        for e in graph.edges():
            if e.src not in graph.node_ids():
                continue
            if _node_type(graph, e.src) != NodeType.DATABASE:
                continue
            if e.edge_type == EdgeType.CALLS:
                bad.append(f"database {e.src} must not call {e.dst}")
        return bad

    return TypeConstraint("type_db_no_calls", "Databases must not initiate calls.", check)


def only_workers_write_to_db(db_id: str) -> PolicyConstraint:
    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        for e in graph.edges():
            if e.dst == db_id and e.edge_type == EdgeType.WRITES_TO:
                if _node_type(graph, e.src) != NodeType.WORKER:
                    bad.append(f"only workers may write to {db_id}; violation: {e.src}")
        return bad

    return PolicyConstraint(f"policy_only_worker_writes_{db_id}", f"Only worker services may write to {db_id}.", check)


def public_service_no_direct_storage(public_ids: list[str], storage_ids: list[str]) -> PolicyConstraint:
    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        for e in graph.edges():
            if e.src in public_ids and e.dst in storage_ids:
                if e.edge_type in (EdgeType.READS_FROM, EdgeType.WRITES_TO, EdgeType.CALLS):
                    bad.append(f"public-facing {e.src} cannot directly access storage {e.dst} ({e.edge_type.value})")
        return bad

    return PolicyConstraint(
        "policy_public_no_direct_storage",
        "Public-facing services cannot directly access analytics storage.",
        check,
    )


def payment_calls_require_auth(
    payment_node_ids: list[str],
    auth_gateway_id: str,
) -> PolicyConstraint:
    """Services that call payment APIs must authenticate with the designated auth gateway."""

    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        for e in graph.edges():
            if e.edge_type != EdgeType.CALLS:
                continue
            if e.dst not in payment_node_ids:
                continue
            if not _has_edge(graph, e.src, auth_gateway_id, EdgeType.AUTHENTICATES_WITH):
                bad.append(f"{e.src} calls payment node {e.dst} but lacks auth to {auth_gateway_id}")
        return bad

    return PolicyConstraint(
        "policy_payment_requires_auth",
        "Any service that calls a payment endpoint must authenticate with AuthGateway.",
        check,
    )


def reachable_from_entrypoints(entry_ids: list[str], required_nodes: list[str] | None = None) -> TopologyConstraint:
    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        reach = _reachable_from(graph, entry_ids)
        targets = required_nodes or [n for n in graph.node_ids()]
        for nid in targets:
            if not graph.has_node(nid):
                continue
            if nid not in reach:
                bad.append(f"node {nid} not reachable from entrypoints {entry_ids}")
        return bad

    return TopologyConstraint(
        "topology_reachable_from_entry",
        "Graph must remain reachable from designated entrypoints along dependency edges.",
        check,
    )


def forbid_direct_edge(src: str, dst: str, edge_types: list[EdgeType] | None = None) -> TopologyConstraint:
    types = edge_types or list(EdgeType)

    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        for et in types:
            if _has_edge(graph, src, dst, et):
                bad.append(f"forbidden direct edge {src} -{et.value}-> {dst}")
        return bad

    return TopologyConstraint(
        f"topology_forbid_{src}_to_{dst}",
        f"Direct dependency from {src} to {dst} is disallowed (mediation required).",
        check,
    )


def no_conflicting_duplicate_edges(
    pairs: list[tuple[str, str]],
    incompatible_pairs: list[tuple[EdgeType, EdgeType]],
) -> TopologyConstraint:
    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        for a, b in pairs:
            types_a = {e.edge_type for e in graph.edges() if e.src == a and e.dst == b}
            for t1, t2 in incompatible_pairs:
                if t1 in types_a and t2 in types_a:
                    bad.append(f"incompatible edge types {t1.value} and {t2.value} between {a} and {b}")
        return bad

    return TopologyConstraint(
        "topology_no_incompatible_dup_edges",
        "No duplicate incompatible edge types between the same node pair when disallowed.",
        check,
    )


def publish_requires_consumer(publisher: str, queue: str) -> PathConstraint:
    def check(graph: ServiceGraph) -> list[str]:
        if not _has_edge(graph, publisher, queue, EdgeType.PUBLISHES_TO):
            return []
        consumers = [
            e.src
            for e in graph.edges()
            if e.dst == queue and e.edge_type == EdgeType.CONSUMES_FROM and _node_type(graph, e.src) == NodeType.WORKER
        ]
        if not consumers:
            return [f"{publisher} publishes to {queue} but no worker consumes from {queue}"]
        return []

    return PathConstraint(
        f"path_publish_consumer_{publisher}_{queue}",
        f"If {publisher} publishes to {queue}, some worker must consume from that queue.",
        check,
    )


def writes_to_db_requires_auth(db_ids: list[str], auth_id: str) -> PathConstraint:
    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        for e in graph.edges():
            if e.edge_type != EdgeType.WRITES_TO or e.dst not in db_ids:
                continue
            if not _has_edge(graph, e.src, auth_id, EdgeType.AUTHENTICATES_WITH):
                bad.append(f"{e.src} writes to {e.dst} but does not authenticate with {auth_id}")
        return bad

    return PathConstraint(
        "path_writes_require_auth",
        "Any component that writes to a protected DB must authenticate with the auth service.",
        check,
    )


def calls_payments_requires_auth_gateway(
    payments_ids: list[str],
    auth_gateway: str,
) -> PathConstraint:
    """Alias-style: ensures authenticate_with auth_gateway if any calls edge to payments."""

    def check(graph: ServiceGraph) -> list[str]:
        bad: list[str] = []
        for e in graph.edges():
            if e.edge_type != EdgeType.CALLS or e.dst not in payments_ids:
                continue
            if not _has_edge(graph, e.src, auth_gateway, EdgeType.AUTHENTICATES_WITH):
                bad.append(f"{e.src} calls {e.dst} but missing authenticate_with {auth_gateway}")
        return bad

    return PathConstraint(
        "path_payments_auth_dependency",
        "Services depending on PaymentsAPI must also authenticate with AuthGateway.",
        check,
    )


def evaluate_constraints(graph: ServiceGraph, constraints: list[Constraint]) -> ConstraintResult:
    violations: list[str] = []
    for c in constraints:
        v = c.evaluate(graph)
        for msg in v:
            violations.append(f"[{c.constraint_id}] {msg}")
    summary = {"total_constraints": len(constraints), "violated": len(violations)}
    return ConstraintResult(passed=len(violations) == 0, violations=violations, summary=summary)
