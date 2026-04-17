from infragraph.constraint_loader import instantiate_constraints
from infragraph.domains.ecommerce import ecommerce_blueprint
from infragraph.graph import Edge, EdgeType


def test_ecommerce_constraints_pass_on_gold():
    bp = ecommerce_blueprint()
    cs = instantiate_constraints(bp.constraint_specs)
    violations = []
    for c in cs:
        violations.extend(c.evaluate(bp.gold))
    assert not violations


def test_forbid_direct_checkout_ordersdb():
    bp = ecommerce_blueprint()
    g = bp.gold.copy()
    g.add_edge(Edge("Checkout", "OrdersDB", EdgeType.WRITES_TO))
    cs = instantiate_constraints(bp.constraint_specs)
    v = []
    for c in cs:
        v.extend(c.evaluate(g))
    assert any("forbidden direct edge" in x for x in v)
