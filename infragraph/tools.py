"""Tool API for agents operating on the benchmark environment."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from infragraph.artifacts import render_artifact_dict
from infragraph.constraints import evaluate_constraints
from infragraph.graph import Edge, EdgeType, ServiceGraph
from infragraph.task_types import Task


@dataclass
class ToolResult:
    ok: bool
    message: str
    data: dict[str, Any] = field(default_factory=dict)


class InfraGraphToolkit:
    """Callable tools over a mutable working graph bound to a task."""

    def __init__(self, task: Task, working_graph: ServiceGraph) -> None:
        self._task = task
        self._graph = working_graph
        self._artifact_index: dict[str, dict[str, Any]] = {
            a["artifact_id"]: a for a in task.artifacts if "artifact_id" in a
        }

    @property
    def graph(self) -> ServiceGraph:
        return self._graph

    def list_artifacts(self) -> ToolResult:
        return ToolResult(True, "artifact ids", {"artifact_ids": list(self._task.artifact_ids)})

    def read_artifact(self, artifact_id: str) -> ToolResult:
        a = self._artifact_index.get(artifact_id)
        if not a:
            return ToolResult(False, f"unknown artifact_id {artifact_id}")
        text = render_artifact_dict(a)
        return ToolResult(True, "artifact body", {"artifact_id": artifact_id, "text": text, "raw": a})

    def list_nodes(self) -> ToolResult:
        return ToolResult(True, "nodes", {"nodes": self._task.nodes})

    def view_current_graph(self) -> ToolResult:
        return ToolResult(True, "current graph", {"graph_text": self._graph.pretty_print(), "graph_dict": self._graph.to_dict()})

    def add_edge(self, src: str, dst: str, edge_type: str) -> ToolResult:
        try:
            et = EdgeType(edge_type)
        except ValueError:
            return ToolResult(False, f"invalid edge_type {edge_type}")
        ok = self._graph.add_edge(Edge(src, dst, et))
        if not ok:
            return ToolResult(False, "add_edge failed: missing endpoint node in working graph")
        return ToolResult(True, "edge added", {"edge": {"src": src, "dst": dst, "edge_type": et.value}})

    def remove_edge(self, src: str, dst: str, edge_type: str | None = None) -> ToolResult:
        et = EdgeType(edge_type) if edge_type else None
        n = self._graph.remove_edge(src, dst, et)
        return ToolResult(True, f"removed {n} edge(s)", {"removed": n})

    def list_constraints(self) -> ToolResult:
        specs = self._task.constraint_specs
        return ToolResult(True, "constraints (specs only)", {"constraints": specs})

    def check_constraints(self) -> ToolResult:
        res = evaluate_constraints(self._graph, self._task.constraints)
        return ToolResult(
            res.passed,
            "constraint check complete",
            {"passed": res.passed, "violations": res.violations, "summary": res.summary},
        )

    def validate_graph(self) -> ToolResult:
        issues = self._graph.validate_structure()
        return ToolResult(len(issues) == 0, "structural validation", {"issues": issues})

    def reset_graph(self, to_initial: bool = True) -> ToolResult:
        base = self._task.initial_graph.copy() if to_initial else ServiceGraph.from_dict({"nodes": self._task.nodes, "edges": []})
        self._graph = base
        return ToolResult(True, "graph reset", {"graph_dict": self._graph.to_dict()})

    def list_node_metadata(self) -> ToolResult:
        meta = {n["node_id"]: n.get("metadata", {}) for n in self._task.nodes if "node_id" in n}
        return ToolResult(True, "node metadata", {"metadata": meta})

    def describe_node(self, node_id: str) -> ToolResult:
        for n in self._task.nodes:
            if n.get("node_id") == node_id:
                return ToolResult(True, "node description", {"node": n})
        return ToolResult(False, f"unknown node {node_id}")

    def explain_violations(self) -> ToolResult:
        res = evaluate_constraints(self._graph, self._task.constraints)
        lines = res.violations if res.violations else ["(none)"]
        return ToolResult(res.passed, "violations", {"text": "\n".join(lines), "violations": res.violations})

    def dispatch(self, tool_name: str, args: dict[str, Any]) -> ToolResult:
        table: dict[str, Callable[..., ToolResult]] = {
            "list_artifacts": lambda **_: self.list_artifacts(),
            "read_artifact": lambda **kw: self.read_artifact(kw["artifact_id"]),
            "list_nodes": lambda **_: self.list_nodes(),
            "view_current_graph": lambda **_: self.view_current_graph(),
            "add_edge": lambda **kw: self.add_edge(kw["src"], kw["dst"], kw["edge_type"]),
            "remove_edge": lambda **kw: self.remove_edge(kw["src"], kw["dst"], kw.get("edge_type")),
            "list_constraints": lambda **_: self.list_constraints(),
            "check_constraints": lambda **_: self.check_constraints(),
            "validate_graph": lambda **_: self.validate_graph(),
            "reset_graph": lambda **kw: self.reset_graph(bool(kw.get("to_initial", True))),
            "list_node_metadata": lambda **_: self.list_node_metadata(),
            "describe_node": lambda **kw: self.describe_node(kw["node_id"]),
            "explain_violations": lambda **_: self.explain_violations(),
        }
        fn = table.get(tool_name)
        if not fn:
            return ToolResult(False, f"unknown tool {tool_name}")
        try:
            return fn(**args)
        except TypeError as e:
            return ToolResult(False, f"bad args for {tool_name}: {e}")
