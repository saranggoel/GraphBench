"""Generate operational artifacts from a gold graph."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

from infragraph.artifacts import (
    ArchitectureNote,
    DeployManifest,
    InteractionLog,
    OwnershipDoc,
    PolicyDoc,
    manifest_from_graph,
)
from infragraph.generators.base import DomainBlueprint
from infragraph.generators import noise as nz
from infragraph.graph import EdgeType, NodeType, ServiceGraph


@dataclass
class ArtifactGenConfig:
    include_architecture: bool = True
    include_manifests: bool = True
    include_logs: bool = True
    include_policy: bool = True
    include_ownership: bool = True
    stale_note: bool = False
    soft_contradiction: bool = False
    omission_bullets: bool = False
    distractor_bullets: bool = False
    manifest_paraphrase: bool = False
    manifest_omission: bool = False
    # --- frontier / difficulty tuning ---
    architecture_vague: bool = False
    architecture_extra_omissions: int = 0
    manifest_upstream_omit_probability: float = 0.0
    manifest_env_omit_probability: float = 0.0
    manifest_service_coverage: float = 1.0
    log_edge_fraction: float = 1.0
    log_max_lines: int | None = None
    # If set, log snippets only include these edge kinds (e.g. only CALLS hides queue evidence).
    log_only_edge_types: tuple[EdgeType, ...] | None = None


def _nodes_payload(graph: ServiceGraph) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for n in sorted(graph.nodes(), key=lambda x: x.node_id):
        tags: list[str] = []
        if n.metadata.get("public_facing"):
            tags.append("public-facing")
        if n.node_type == NodeType.WORKER:
            tags.append("worker-only")
        if n.node_type == NodeType.DATABASE:
            tags.append("db-writer-restricted")
        out.append(
            {
                "id": n.node_id,
                "description": f"{n.node_type.value} component owned by platform team",
                "tags": tags,
                "allowed_dependencies": [],
            }
        )
    return out


def _architecture_bullets(
    g: ServiceGraph,
    cfg: ArtifactGenConfig,
    rng: random.Random,
) -> list[str]:
    bullets: list[str] = []
    for e in g.edges():
        if e.edge_type == EdgeType.CALLS:
            bullets.append(nz.vague_call_hint(e.src, e.dst, rng) if cfg.architecture_vague else nz.paraphrase_calls(e.src, e.dst, rng))
        elif e.edge_type == EdgeType.PUBLISHES_TO:
            bullets.append(nz.vague_publish_hint(e.src, e.dst, rng) if cfg.architecture_vague else f"{e.src} enqueues work on {e.dst} for asynchronous processing.")
        elif e.edge_type == EdgeType.CONSUMES_FROM:
            bullets.append(nz.vague_consume_hint(e.src, e.dst, rng) if cfg.architecture_vague else f"{e.src} drains backlog from {e.dst}.")
        elif e.edge_type == EdgeType.WRITES_TO:
            bullets.append(nz.vague_write_hint(e.src, e.dst, rng) if cfg.architecture_vague else f"{e.src} persists state into {e.dst}.")
        elif e.edge_type == EdgeType.AUTHENTICATES_WITH:
            bullets.append(nz.vague_auth_hint(e.src, e.dst, rng) if cfg.architecture_vague else f"{e.src} obtains tokens from {e.dst}.")
    if cfg.omission_bullets:
        bullets = nz.omit_random_bullet(bullets, rng)
    for _ in range(max(0, cfg.architecture_extra_omissions)):
        if len(bullets) <= 2:
            break
        bullets = nz.omit_random_bullet(bullets, rng)
    return bullets


def build_default_artifacts(bp: DomainBlueprint, cfg: ArtifactGenConfig, rng: random.Random) -> list[dict[str, Any]]:
    g = bp.gold
    arts: list[dict[str, Any]] = []

    if cfg.include_architecture:
        bullets = _architecture_bullets(g, cfg, rng)
        if bp.domain_id == "ecommerce" and cfg.stale_note:
            bullets.append(nz.stale_dependency_bullet("Checkout", "OrdersDB", rng))
        elif bp.domain_id == "payments" and cfg.stale_note:
            bullets.append(nz.stale_dependency_bullet("BillingAPI", "LedgerDB", rng))
        if cfg.soft_contradiction:
            if bp.domain_id == "ecommerce":
                bullets.append(nz.soft_contradiction_note("Checkout", "OrdersDB", "OrderQueue + OrderWorker"))
            elif bp.domain_id == "payments":
                bullets.append(nz.soft_contradiction_note("BillingAPI", "LedgerDB", "PayoutQueue + LedgerWorker"))
        if cfg.distractor_bullets:
            bullets = nz.inject_distractor_bullets(bullets, rng, k=1)
        note = ArchitectureNote(f"{bp.domain_id}_arch", "High-level dependency bullets", bullets=bullets)
        arts.append(note.to_dict())

    if cfg.include_manifests:
        services = [n.node_id for n in g.nodes() if n.node_type in (NodeType.SERVICE, NodeType.WORKER)]
        for sid in sorted(set(services)):
            if rng.random() > cfg.manifest_service_coverage:
                continue
            m = manifest_from_graph(g, sid, f"{bp.domain_id}_manifest_{sid}", f"k8s rollout — {sid}")
            body = m.yaml_body
            if cfg.manifest_upstream_omit_probability and rng.random() < cfg.manifest_upstream_omit_probability:
                body = nz.strip_upstream_calls_section(body)
            if cfg.manifest_env_omit_probability > 0:
                body = nz.strip_env_section_partial(body, rng, cfg.manifest_env_omit_probability)
            if cfg.manifest_paraphrase:
                body = nz.maybe_corrupt_manifest_yaml(body, rng, p=0.35)
            if cfg.manifest_omission:
                body = nz.strip_one_upstream_block(body, rng)
            arts.append(DeployManifest(m.artifact_id, m.title, yaml_body=body).to_dict())

    if cfg.include_logs:
        lines: list[str] = []
        kinds = cfg.log_only_edge_types
        for e in g.edges():
            if kinds is not None and e.edge_type not in kinds:
                continue
            if e.edge_type == EdgeType.CALLS:
                lines.append(f"INFO request_id=... caller={e.src} downstream={e.dst} latency_ms=...")
            elif e.edge_type == EdgeType.PUBLISHES_TO:
                lines.append(f"INFO producer={e.src} topic={e.dst} event=job.enqueued")
            elif e.edge_type == EdgeType.CONSUMES_FROM:
                lines.append(f"INFO consumer={e.src} queue={e.dst} batch=32 committed_offsets=true")
        rng.shuffle(lines)
        frac = max(0.0, min(1.0, cfg.log_edge_fraction))
        k = max(1, int(len(lines) * frac)) if lines else 0
        picked = lines[:k] if k else []
        if cfg.log_max_lines is not None and picked:
            picked = picked[: max(1, cfg.log_max_lines)]
        arts.append(InteractionLog(f"{bp.domain_id}_logs", "Sampled production traffic (5m window)", lines=picked).to_dict())

    if cfg.include_policy:
        rules = [
            "Treat manifests and logs as hints; reconcile conflicts against explicit policy constraints.",
            "Workers own database writes for transactional tables.",
            "Payment-adjacent calls require authentication to the org auth gateway.",
        ]
        if bp.domain_id == "ecommerce":
            rules.insert(0, "Checkout must not open direct database connections to OrdersDB; use the order pipeline.")
        if bp.domain_id == "payments":
            rules.insert(0, "BillingAPI must not write to LedgerDB directly; ledger changes go through the payout consumer path.")
        if bp.domain_id == "analytics":
            rules.insert(0, "Public ingest endpoints must not read/write feature storage directly.")
        arts.append(PolicyDoc(f"{bp.domain_id}_policy", "Access and dependency guardrails", rules=rules).to_dict())

    if cfg.include_ownership:
        svcs = _nodes_payload(g)
        arts.append(OwnershipDoc(f"{bp.domain_id}_ownership", "Service catalog excerpt", services=svcs).to_dict())

    return arts
