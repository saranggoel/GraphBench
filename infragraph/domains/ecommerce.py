"""E-commerce checkout reference architecture."""

from __future__ import annotations

from infragraph.generators.base import DomainBlueprint
from infragraph.graph import Edge, EdgeType, Node, NodeType, ServiceGraph


def ecommerce_blueprint() -> DomainBlueprint:
    g = ServiceGraph()
    nodes = [
        Node("Checkout", NodeType.SERVICE, {"public_facing": True, "image": "checkout:1.4"}),
        Node("Cart", NodeType.SERVICE, {"image": "cart:2.0"}),
        Node("Inventory", NodeType.SERVICE, {"image": "inventory:1.1"}),
        Node("Pricing", NodeType.SERVICE, {"image": "pricing:0.9"}),
        Node("OrderWorker", NodeType.WORKER, {"image": "order-worker:3.2"}),
        Node("OrdersDB", NodeType.DATABASE, {}),
        Node("OrderQueue", NodeType.QUEUE, {}),
        Node("AuthGateway", NodeType.AUTH, {}),
        Node("PaymentsAPI", NodeType.EXTERNAL_API, {}),
    ]
    for n in nodes:
        g.add_node(n)

    edges = [
        Edge("Checkout", "Cart", EdgeType.CALLS),
        Edge("Checkout", "Inventory", EdgeType.CALLS),
        Edge("Checkout", "Pricing", EdgeType.CALLS),
        Edge("Checkout", "PaymentsAPI", EdgeType.CALLS),
        Edge("Checkout", "OrderQueue", EdgeType.PUBLISHES_TO),
        Edge("Checkout", "AuthGateway", EdgeType.AUTHENTICATES_WITH),
        Edge("OrderWorker", "OrderQueue", EdgeType.CONSUMES_FROM),
        Edge("OrderWorker", "OrdersDB", EdgeType.WRITES_TO),
        Edge("OrderWorker", "AuthGateway", EdgeType.AUTHENTICATES_WITH),
    ]
    for e in edges:
        g.add_edge(e)

    specs: list[dict] = [
        {"name": "no_queue_calls_service", "args": {}},
        {"name": "only_service_worker_publish_to_queue", "args": {}},
        {"name": "databases_do_not_call", "args": {}},
        {"name": "only_workers_write_to_db", "args": {"db_id": "OrdersDB"}},
        {"name": "payment_calls_require_auth", "args": {"payment_node_ids": ["PaymentsAPI"], "auth_gateway_id": "AuthGateway"}},
        {"name": "reachable_from_entrypoints", "args": {"entry_ids": ["Checkout"], "required_nodes": None}},
        {"name": "forbid_direct_edge", "args": {"src": "Checkout", "dst": "OrdersDB", "edge_types": ["writes_to", "reads_from"]}},
        {"name": "publish_requires_consumer", "args": {"publisher": "Checkout", "queue": "OrderQueue"}},
        {"name": "writes_to_db_requires_auth", "args": {"db_ids": ["OrdersDB"], "auth_id": "AuthGateway"}},
        {"name": "calls_payments_requires_auth_gateway", "args": {"payments_ids": ["PaymentsAPI"], "auth_gateway": "AuthGateway"}},
    ]

    return DomainBlueprint(
        domain_id="ecommerce",
        description="Checkout-centric commerce stack with queue-mediated order persistence.",
        gold=g,
        constraint_specs=specs,
    )
