"""Plausible-but-wrong edges for harder initial graphs (not in gold)."""

from __future__ import annotations

import random

from infragraph.graph import Edge, EdgeType, ServiceGraph

# Tempting mistakes: forbidden topology, wrong mediation, or wrong actor for writes.

ECOMMERCE_DECOYS: list[Edge] = [
    Edge("Checkout", "OrdersDB", EdgeType.WRITES_TO),
    Edge("Checkout", "OrdersDB", EdgeType.READS_FROM),
    Edge("OrderQueue", "Checkout", EdgeType.CALLS),
    Edge("Cart", "PaymentsAPI", EdgeType.CALLS),
    Edge("Pricing", "OrderQueue", EdgeType.CONSUMES_FROM),
    Edge("Checkout", "OrderQueue", EdgeType.CONSUMES_FROM),
]

PAYMENTS_DECOYS: list[Edge] = [
    Edge("BillingAPI", "LedgerDB", EdgeType.WRITES_TO),
    Edge("BillingAPI", "LedgerDB", EdgeType.READS_FROM),
    Edge("PayoutQueue", "BillingAPI", EdgeType.CALLS),
    Edge("LedgerWorker", "ExternalBankAPI", EdgeType.CALLS),
    Edge("FraudService", "PayoutQueue", EdgeType.PUBLISHES_TO),
]

ANALYTICS_DECOYS: list[Edge] = [
    Edge("EventCollector", "FeatureStore", EdgeType.READS_FROM),
    Edge("EventCollector", "FeatureStore", EdgeType.WRITES_TO),
    Edge("DashboardAPI", "FeatureStore", EdgeType.WRITES_TO),
    Edge("StreamQueue", "EventCollector", EdgeType.CALLS),
    Edge("AggregatorWorker", "DashboardAPI", EdgeType.CALLS),
]

_POOLS: dict[str, list[Edge]] = {
    "ecommerce": ECOMMERCE_DECOYS,
    "payments": PAYMENTS_DECOYS,
    "analytics": ANALYTICS_DECOYS,
}


def sample_decoy_edges(domain: str, gold: ServiceGraph, rng: random.Random, count: int) -> list[Edge]:
    """Return up to ``count`` decoy edges not present in ``gold``."""
    pool = list(_POOLS.get(domain, []))
    gold_edges = gold.edge_set()
    candidates = [e for e in pool if e not in gold_edges]
    rng.shuffle(candidates)
    return candidates[: max(0, count)]
