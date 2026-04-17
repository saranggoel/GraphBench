"""Generate benchmark tasks from blueprints and noise configs."""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass

from infragraph.generators.artifact_generator import ArtifactGenConfig, build_default_artifacts
from infragraph.generators.base import DomainBlueprint
from infragraph.generators.decoy_edges import sample_decoy_edges
from infragraph.graph import Edge, Node, ServiceGraph
from infragraph.qa.validate_task import validate_task_heuristic
from infragraph.task_types import Task


@dataclass
class TaskGenerationConfig:
    """``decoy_initial_edges``: tempting false edges on ``initial_graph`` (must be removed)."""

    seed: int | None = None
    artifact: ArtifactGenConfig | None = None
    partial_initial: bool = False
    difficulty: str | None = None
    decoy_initial_edges: int = 0


def _graph_nodes_payload(graph: ServiceGraph) -> list[dict]:
    return [n.to_dict() for n in sorted(graph.nodes(), key=lambda x: x.node_id)]


def _partial_graph(gold: ServiceGraph, rng: random.Random, fraction_edges: float = 0.25) -> ServiceGraph:
    g = ServiceGraph()
    for n in gold.nodes():
        g.add_node(Node(n.node_id, n.node_type, dict(n.metadata)))
    edges = list(gold.edges())
    rng.shuffle(edges)
    k = max(1, int(len(edges) * fraction_edges))
    for e in edges[:k]:
        g.add_edge(e)
    return g


def build_task_from_blueprint(
    bp: DomainBlueprint,
    *,
    task_id: str | None = None,
    cfg: TaskGenerationConfig | None = None,
) -> Task:
    cfg = cfg or TaskGenerationConfig()
    rng = random.Random(cfg.seed if cfg.seed is not None else random.randrange(1 << 30))
    art_cfg = cfg.artifact or ArtifactGenConfig()
    artifacts = build_default_artifacts(bp, art_cfg, rng)
    artifact_ids = [a["artifact_id"] for a in artifacts]

    initial = ServiceGraph()
    if cfg.partial_initial:
        initial = _partial_graph(bp.gold, rng)
    else:
        for n in bp.gold.nodes():
            initial.add_node(Node(n.node_id, n.node_type, dict(n.metadata)))

    if cfg.decoy_initial_edges > 0:
        for e in sample_decoy_edges(bp.domain_id, bp.gold, rng, cfg.decoy_initial_edges):
            initial.add_edge(Edge(e.src, e.dst, e.edge_type))

    task = Task(
        task_id=task_id or f"{bp.domain_id}_{uuid.uuid4().hex[:8]}",
        domain=bp.domain_id,
        user_request=(
            "Reconstruct the service dependency graph from the provided operational artifacts. "
            "The output should reflect actual runtime/service dependencies and satisfy all policy constraints."
        ),
        nodes=_graph_nodes_payload(bp.gold),
        artifact_ids=artifact_ids,
        artifacts=artifacts,
        gold_graph=bp.gold,
        initial_graph=initial,
        constraint_specs=list(bp.constraint_specs),
        metadata={
            "blueprint": bp.domain_id,
            "artifact_config": art_cfg.__dict__,
            "decoy_initial_edges": cfg.decoy_initial_edges,
        },
        difficulty=cfg.difficulty,
    )
    return task


def generate_validated_task(*args, **kwargs) -> Task:
    t = build_task_from_blueprint(*args, **kwargs)
    vr = validate_task_heuristic(t)
    t.metadata["qa"] = vr.to_dict()
    return t


class TaskGenerator:
    """Small facade for batch generation."""

    def __init__(self, cfg: TaskGenerationConfig | None = None) -> None:
        self.cfg = cfg or TaskGenerationConfig()

    def from_blueprint(self, bp: DomainBlueprint, task_id: str | None = None) -> Task:
        return generate_validated_task(bp, task_id=task_id, cfg=self.cfg)
