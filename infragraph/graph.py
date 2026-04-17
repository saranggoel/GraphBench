"""Lightweight service dependency graph representation."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Iterable


class NodeType(str, Enum):
    SERVICE = "service"
    WORKER = "worker"
    DATABASE = "database"
    CACHE = "cache"
    QUEUE = "queue"
    EXTERNAL_API = "external_api"
    AUTH = "auth"
    STORAGE = "storage"


class EdgeType(str, Enum):
    CALLS = "calls"
    READS_FROM = "reads_from"
    WRITES_TO = "writes_to"
    PUBLISHES_TO = "publishes_to"
    CONSUMES_FROM = "consumes_from"
    AUTHENTICATES_WITH = "authenticates_with"


@dataclass
class Node:
    node_id: str
    node_type: NodeType
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["node_type"] = self.node_type.value
        return d

    @staticmethod
    def from_dict(d: dict[str, Any]) -> Node:
        return Node(
            node_id=d["node_id"],
            node_type=NodeType(d["node_type"]),
            metadata=dict(d.get("metadata") or {}),
        )


@dataclass(frozen=True, order=True)
class Edge:
    src: str
    dst: str
    edge_type: EdgeType

    def to_dict(self) -> dict[str, Any]:
        return {"src": self.src, "dst": self.dst, "edge_type": self.edge_type.value}

    @staticmethod
    def from_dict(d: dict[str, Any]) -> Edge:
        return Edge(src=d["src"], dst=d["dst"], edge_type=EdgeType(d["edge_type"]))


class ServiceGraph:
    """Mutable graph of services and infrastructure dependencies."""

    def __init__(self) -> None:
        self._nodes: dict[str, Node] = {}
        self._edges: set[Edge] = set()

    def copy(self) -> ServiceGraph:
        g = ServiceGraph()
        for n in self._nodes.values():
            g.add_node(Node(n.node_id, n.node_type, dict(n.metadata)))
        for e in self._edges:
            g._edges.add(e)
        return g

    def add_node(self, node: Node) -> None:
        self._nodes[node.node_id] = node

    def remove_node(self, node_id: str) -> None:
        if node_id not in self._nodes:
            return
        del self._nodes[node_id]
        self._edges = {e for e in self._edges if e.src != node_id and e.dst != node_id}

    def get_node(self, node_id: str) -> Node | None:
        return self._nodes.get(node_id)

    def has_node(self, node_id: str) -> bool:
        return node_id in self._nodes

    def nodes(self) -> Iterable[Node]:
        return self._nodes.values()

    def node_ids(self) -> list[str]:
        return sorted(self._nodes.keys())

    def add_edge(self, edge: Edge) -> bool:
        if edge.src not in self._nodes or edge.dst not in self._nodes:
            return False
        self._edges.add(edge)
        return True

    def remove_edge(self, src: str, dst: str, edge_type: EdgeType | None = None) -> int:
        removed = 0
        to_remove: list[Edge] = []
        for e in self._edges:
            if e.src == src and e.dst == dst:
                if edge_type is None or e.edge_type == edge_type:
                    to_remove.append(e)
        for e in to_remove:
            self._edges.discard(e)
            removed += 1
        return removed

    def has_edge(self, src: str, dst: str, edge_type: EdgeType | None = None) -> bool:
        for e in self._edges:
            if e.src == src and e.dst == dst:
                if edge_type is None or e.edge_type == edge_type:
                    return True
        return False

    def edges(self) -> Iterable[Edge]:
        return iter(sorted(self._edges))

    def edge_set(self) -> set[Edge]:
        return set(self._edges)

    def neighbors_out(self, node_id: str) -> list[Edge]:
        return sorted([e for e in self._edges if e.src == node_id])

    def neighbors_in(self, node_id: str) -> list[Edge]:
        return sorted([e for e in self._edges if e.dst == node_id])

    def pretty_print(self) -> str:
        lines = ["Nodes:"]
        for n in sorted(self._nodes.values(), key=lambda x: x.node_id):
            meta = f" {n.metadata}" if n.metadata else ""
            lines.append(f"  - {n.node_id} ({n.node_type.value}){meta}")
        lines.append("Edges:")
        for e in sorted(self._edges, key=lambda x: (x.src, x.dst, x.edge_type.value)):
            lines.append(f"  - {e.src} --{e.edge_type.value}--> {e.dst}")
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [n.to_dict() for n in sorted(self._nodes.values(), key=lambda x: x.node_id)],
            "edges": [e.to_dict() for e in sorted(self._edges, key=lambda x: (x.src, x.dst, x.edge_type.value))],
        }

    @staticmethod
    def from_dict(d: dict[str, Any]) -> ServiceGraph:
        g = ServiceGraph()
        for nd in d.get("nodes", []):
            g.add_node(Node.from_dict(nd))
        for ed in d.get("edges", []):
            g.add_edge(Edge.from_dict(ed))
        return g

    def to_json(self, indent: int | None = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @staticmethod
    def from_json(s: str) -> ServiceGraph:
        return ServiceGraph.from_dict(json.loads(s))

    def validate_structure(self) -> list[str]:
        """Return structural issues (missing endpoints, unknown enums)."""
        issues: list[str] = []
        for e in self._edges:
            if e.src not in self._nodes:
                issues.append(f"edge {e} references missing src node {e.src}")
            if e.dst not in self._nodes:
                issues.append(f"edge {e} references missing dst node {e.dst}")
        for n in self._nodes.values():
            try:
                NodeType(n.node_type.value)
            except ValueError:
                issues.append(f"unknown node_type on {n.node_id}")
        return issues
