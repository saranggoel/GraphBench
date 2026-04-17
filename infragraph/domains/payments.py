"""Payments / billing reference architecture."""

from __future__ import annotations

from infragraph.generators.base import DomainBlueprint
from infragraph.graph import Edge, EdgeType, Node, NodeType, ServiceGraph


def payments_blueprint() -> DomainBlueprint:
    g = ServiceGraph()
    for n in [
        Node("BillingAPI", NodeType.SERVICE, {"public_facing": True}),
        Node("LedgerWorker", NodeType.WORKER, {}),
        Node("FraudService", NodeType.SERVICE, {}),
        Node("LedgerDB", NodeType.DATABASE, {}),
        Node("PayoutQueue", NodeType.QUEUE, {}),
        Node("AuthService", NodeType.AUTH, {}),
        Node("ExternalBankAPI", NodeType.EXTERNAL_API, {}),
    ]:
        g.add_node(n)

    for e in [
        Edge("BillingAPI", "FraudService", EdgeType.CALLS),
        Edge("BillingAPI", "ExternalBankAPI", EdgeType.CALLS),
        Edge("BillingAPI", "PayoutQueue", EdgeType.PUBLISHES_TO),
        Edge("BillingAPI", "AuthService", EdgeType.AUTHENTICATES_WITH),
        Edge("LedgerWorker", "PayoutQueue", EdgeType.CONSUMES_FROM),
        Edge("LedgerWorker", "LedgerDB", EdgeType.WRITES_TO),
        Edge("LedgerWorker", "AuthService", EdgeType.AUTHENTICATES_WITH),
    ]:
        g.add_edge(e)

    specs: list[dict] = [
        {"name": "no_queue_calls_service", "args": {}},
        {"name": "only_service_worker_publish_to_queue", "args": {}},
        {"name": "only_workers_write_to_db", "args": {"db_id": "LedgerDB"}},
        {"name": "reachable_from_entrypoints", "args": {"entry_ids": ["BillingAPI"], "required_nodes": None}},
        {"name": "publish_requires_consumer", "args": {"publisher": "BillingAPI", "queue": "PayoutQueue"}},
        {"name": "writes_to_db_requires_auth", "args": {"db_ids": ["LedgerDB"], "auth_id": "AuthService"}},
        {"name": "forbid_direct_edge", "args": {"src": "BillingAPI", "dst": "LedgerDB", "edge_types": ["writes_to", "reads_from"]}},
    ]

    return DomainBlueprint(
        domain_id="payments",
        description="Billing API publishes payout jobs consumed by ledger workers.",
        gold=g,
        constraint_specs=specs,
    )
