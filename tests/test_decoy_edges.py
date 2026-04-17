import random

from infragraph.domains.ecommerce import ecommerce_blueprint
from infragraph.generators.decoy_edges import sample_decoy_edges
from infragraph.graph import Edge, EdgeType


def test_decoys_not_in_gold():
    bp = ecommerce_blueprint()
    rng = random.Random(0)
    decoys = sample_decoy_edges("ecommerce", bp.gold, rng, 5)
    gold = bp.gold.edge_set()
    for e in decoys:
        assert e not in gold


def test_pool_contains_forbidden_checkout_db_edge():
    bp = ecommerce_blueprint()
    forbidden = Edge("Checkout", "OrdersDB", EdgeType.WRITES_TO)
    assert forbidden not in bp.gold.edge_set()
    rng = random.Random(0)
    assert forbidden in sample_decoy_edges("ecommerce", bp.gold, rng, 10)
