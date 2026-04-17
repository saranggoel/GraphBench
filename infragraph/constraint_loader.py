"""Instantiate constraints from JSON-friendly specs."""

from __future__ import annotations

from typing import Any

from infragraph import constraints as C
from infragraph.graph import EdgeType


def instantiate_constraints(specs: list[dict[str, Any]]) -> list[C.Constraint]:
    out: list[C.Constraint] = []
    for spec in specs:
        name = spec["name"]
        args = dict(spec.get("args") or {})
        if name not in _BUILDERS:
            raise KeyError(f"unknown constraint spec: {name}")
        out.append(_BUILDERS[name](**args))
    return out


_BUILDERS: dict[str, Any] = {
    "no_queue_calls_service": lambda **_: C.no_queue_calls_service(),
    "only_service_worker_publish_to_queue": lambda **_: C.only_service_worker_publish_to_queue(),
    "databases_do_not_call": lambda **_: C.databases_do_not_call(),
    "only_workers_write_to_db": lambda db_id: C.only_workers_write_to_db(db_id),
    "public_service_no_direct_storage": lambda public_ids, storage_ids: C.public_service_no_direct_storage(
        list(public_ids), list(storage_ids)
    ),
    "payment_calls_require_auth": lambda payment_node_ids, auth_gateway_id: C.payment_calls_require_auth(
        list(payment_node_ids), auth_gateway_id
    ),
    "reachable_from_entrypoints": lambda entry_ids, required_nodes=None: C.reachable_from_entrypoints(
        list(entry_ids), list(required_nodes) if required_nodes is not None else None
    ),
    "forbid_direct_edge": lambda src, dst, edge_types=None: C.forbid_direct_edge(
        src, dst, [EdgeType(x) for x in edge_types] if edge_types else None
    ),
    "no_conflicting_duplicate_edges": lambda pairs, incompatible_pairs: C.no_conflicting_duplicate_edges(
        [(a, b) for a, b in pairs],
        [(EdgeType(t1), EdgeType(t2)) for t1, t2 in incompatible_pairs],
    ),
    "publish_requires_consumer": lambda publisher, queue: C.publish_requires_consumer(publisher, queue),
    "writes_to_db_requires_auth": lambda db_ids, auth_id: C.writes_to_db_requires_auth(list(db_ids), auth_id),
    "calls_payments_requires_auth_gateway": lambda payments_ids, auth_gateway: C.calls_payments_requires_auth_gateway(
        list(payments_ids), auth_gateway
    ),
}
