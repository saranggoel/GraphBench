from infragraph.graph import Edge, EdgeType, Node, NodeType, ServiceGraph


def test_graph_add_remove_roundtrip_json():
    g = ServiceGraph()
    g.add_node(Node("A", NodeType.SERVICE, {"k": 1}))
    g.add_node(Node("B", NodeType.DATABASE, {}))
    e = Edge("A", "B", EdgeType.READS_FROM)
    assert g.add_edge(e)
    assert g.has_edge("A", "B", EdgeType.READS_FROM)
    g2 = ServiceGraph.from_json(g.to_json())
    assert g2.edge_set() == g.edge_set()
    assert g.remove_edge("A", "B", EdgeType.READS_FROM) == 1
    assert not g.has_edge("A", "B")


def test_add_edge_requires_endpoints():
    g = ServiceGraph()
    g.add_node(Node("A", NodeType.SERVICE, {}))
    assert not g.add_edge(Edge("A", "Missing", EdgeType.CALLS))
