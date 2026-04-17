"""Benchmark environment: tools, edits, scoring."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from infragraph.evaluator import evaluate_prediction
from infragraph.graph import Node, NodeType, ServiceGraph
from infragraph.task_types import Task
from infragraph.tools import InfraGraphToolkit


@dataclass
class EditRecord:
    op: str
    detail: dict[str, Any]


class InfraGraphEnv:
    """
    Loads a task, exposes tool API, tracks edits, evaluates against hidden gold.

    The gold graph is never exposed through tools.
    """

    def __init__(self, task: Task) -> None:
        self.task = task
        self._working = task.initial_graph.copy()
        self._ensure_all_task_nodes_present()
        self.tools = InfraGraphToolkit(task, self._working)
        self._edits: list[EditRecord] = []

    def _ensure_all_task_nodes_present(self) -> None:
        for raw in self.task.nodes:
            nid = raw.get("node_id")
            if not nid:
                continue
            if not self._working.has_node(nid):
                self._working.add_node(Node(nid, NodeType(raw["node_type"]), dict(raw.get("metadata") or {})))

    def apply_tool(self, tool_name: str, args: dict[str, Any] | None = None) -> ToolResult:
        args = args or {}
        self.tools._graph = self._working
        res = self.tools.dispatch(tool_name, args)
        if tool_name == "add_edge" and res.ok:
            self._edits.append(EditRecord("add_edge", res.data))
        elif tool_name == "remove_edge" and res.ok and (res.data.get("removed") or 0) > 0:
            self._edits.append(EditRecord("remove_edge", {**args, **res.data}))
        elif tool_name == "reset_graph" and res.ok:
            self._edits.append(EditRecord("reset_graph", args))
            self._working = self.tools.graph
        return res

    @property
    def working_graph(self) -> ServiceGraph:
        return self._working

    def edit_count(self) -> int:
        return len(self._edits)

    def evaluate(self) -> EvalReport:
        allowed_ids = {n["node_id"] for n in self.task.nodes if "node_id" in n}
        return evaluate_prediction(
            self._working,
            self.task.gold_graph,
            self.task.constraints,
            self.edit_count(),
            allowed_node_ids=allowed_ids,
        )

    def finalize(self) -> dict[str, Any]:
        rep = self.evaluate()
        return {
            "success": rep.success,
            "exact_match": rep.exact_match,
            "edge_precision": rep.edge_precision,
            "edge_recall": rep.edge_recall,
            "edge_f1": rep.edge_f1,
            "constraints_passed": rep.constraints_passed,
            "violated_constraints": rep.violated_constraints,
            "edit_trace": [e.__dict__ for e in self._edits],
            "edit_count": rep.edit_count,
            "reward": rep.reward,
            "details": rep.details,
        }
