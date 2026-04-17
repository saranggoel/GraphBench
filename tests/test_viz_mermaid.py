from infragraph.domains.ecommerce import ecommerce_blueprint
from infragraph.viz.mermaid import graph_dict_to_mermaid


def test_graph_dict_to_mermaid_contains_edges():
    bp = ecommerce_blueprint()
    d = bp.gold.to_dict()
    m = graph_dict_to_mermaid(d, title_comment="test")
    assert "flowchart LR" in m
    assert "Checkout" in m
    assert "calls" in m or "publishes" in m
