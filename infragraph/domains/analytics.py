"""Analytics / event pipeline reference architecture."""

from __future__ import annotations

from infragraph.generators.base import DomainBlueprint
from infragraph.graph import Edge, EdgeType, Node, NodeType, ServiceGraph


def analytics_blueprint() -> DomainBlueprint:
    g = ServiceGraph()
    for n in [
        Node("EventCollector", NodeType.SERVICE, {"public_facing": True}),
        Node("StreamQueue", NodeType.QUEUE, {}),
        Node("AggregatorWorker", NodeType.WORKER, {}),
        Node("FeatureStore", NodeType.STORAGE, {}),
        Node("DashboardAPI", NodeType.SERVICE, {"public_facing": False}),
        Node("AuthService", NodeType.AUTH, {}),
    ]:
        g.add_node(n)

    for e in [
        Edge("EventCollector", "StreamQueue", EdgeType.PUBLISHES_TO),
        Edge("EventCollector", "AuthService", EdgeType.AUTHENTICATES_WITH),
        Edge("AggregatorWorker", "StreamQueue", EdgeType.CONSUMES_FROM),
        Edge("AggregatorWorker", "FeatureStore", EdgeType.WRITES_TO),
        Edge("AggregatorWorker", "AuthService", EdgeType.AUTHENTICATES_WITH),
        Edge("DashboardAPI", "FeatureStore", EdgeType.READS_FROM),
        Edge("DashboardAPI", "AuthService", EdgeType.AUTHENTICATES_WITH),
    ]:
        g.add_edge(e)

    specs: list[dict] = [
        {"name": "no_queue_calls_service", "args": {}},
        {"name": "only_service_worker_publish_to_queue", "args": {}},
        {"name": "public_service_no_direct_storage", "args": {"public_ids": ["EventCollector"], "storage_ids": ["FeatureStore"]}},
        {"name": "reachable_from_entrypoints", "args": {"entry_ids": ["EventCollector", "DashboardAPI"], "required_nodes": None}},
        {"name": "publish_requires_consumer", "args": {"publisher": "EventCollector", "queue": "StreamQueue"}},
        {"name": "writes_to_db_requires_auth", "args": {"db_ids": ["FeatureStore"], "auth_id": "AuthService"}},
    ]

    return DomainBlueprint(
        domain_id="analytics",
        description="Event ingestion through a stream queue into an aggregator writing feature storage.",
        gold=g,
        constraint_specs=specs,
    )
