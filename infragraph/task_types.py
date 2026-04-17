"""Task schema for graph reconstruction benchmark."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from infragraph.constraint_loader import instantiate_constraints
from infragraph.constraints import Constraint
from infragraph.graph import ServiceGraph


def _graph_to_dict(g: ServiceGraph | None) -> dict[str, Any] | None:
    if g is None:
        return None
    return g.to_dict()


def _graph_from_dict(d: dict[str, Any] | None) -> ServiceGraph | None:
    if d is None:
        return None
    return ServiceGraph.from_dict(d)


@dataclass
class Task:
    task_id: str
    domain: str
    user_request: str
    nodes: list[dict[str, Any]]
    artifact_ids: list[str]
    artifacts: list[dict[str, Any]]
    gold_graph: ServiceGraph
    initial_graph: ServiceGraph
    constraint_specs: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    visible_checks: list[str] = field(default_factory=list)
    hidden_checks: list[str] = field(default_factory=list)
    difficulty: str | None = None

    @property
    def constraints(self) -> list[Constraint]:
        return instantiate_constraints(self.constraint_specs)

    def to_json_dict(self, include_gold: bool = True) -> dict[str, Any]:
        d: dict[str, Any] = {
            "task_id": self.task_id,
            "domain": self.domain,
            "user_request": self.user_request,
            "nodes": self.nodes,
            "artifact_ids": self.artifact_ids,
            "artifacts": self.artifacts,
            "initial_graph": _graph_to_dict(self.initial_graph),
            "constraints": self.constraint_specs,
            "metadata": self.metadata,
            "visible_checks": self.visible_checks,
            "hidden_checks": self.hidden_checks,
            "difficulty": self.difficulty,
        }
        if include_gold:
            d["gold_graph"] = _graph_to_dict(self.gold_graph)
        return d

    def agent_view_dict(self) -> dict[str, Any]:
        d = self.to_json_dict(include_gold=False)
        return d

    @staticmethod
    def from_json_dict(d: dict[str, Any]) -> Task:
        specs = d.get("constraints") or d.get("constraint_specs") or []
        gold = _graph_from_dict(d.get("gold_graph"))
        init = _graph_from_dict(d.get("initial_graph")) or ServiceGraph()
        if gold is None:
            raise ValueError("gold_graph is required in stored task JSON")
        return Task(
            task_id=d["task_id"],
            domain=d["domain"],
            user_request=d["user_request"],
            nodes=list(d.get("nodes") or []),
            artifact_ids=list(d.get("artifact_ids") or []),
            artifacts=list(d.get("artifacts") or []),
            gold_graph=gold,
            initial_graph=init,
            constraint_specs=list(specs),
            metadata=dict(d.get("metadata") or {}),
            visible_checks=list(d.get("visible_checks") or []),
            hidden_checks=list(d.get("hidden_checks") or []),
            difficulty=d.get("difficulty"),
        )

    def save_json(self, path: str, include_gold: bool = True) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_json_dict(include_gold=include_gold), f, indent=2)

    @staticmethod
    def load_json(path: str) -> Task:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return Task.from_json_dict(d)
