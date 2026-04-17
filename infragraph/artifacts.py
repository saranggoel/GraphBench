"""Operational artifacts derived from (hidden) gold graphs."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

from infragraph.graph import Edge, EdgeType, ServiceGraph


class ArtifactKind(str, Enum):
    ARCHITECTURE_NOTE = "architecture_note"
    DEPLOY_MANIFEST = "deploy_manifest"
    INTERACTION_LOG = "interaction_log"
    POLICY_DOC = "policy_doc"
    OWNERSHIP_DOC = "ownership_doc"


class Artifact(Protocol):
    artifact_id: str
    title: str

    @property
    def kind(self) -> ArtifactKind: ...

    def render(self) -> str: ...

    def to_dict(self) -> dict[str, Any]: ...


@dataclass
class ArchitectureNote:
    artifact_id: str
    title: str
    bullets: list[str] = field(default_factory=list)

    @property
    def kind(self) -> ArtifactKind:
        return ArtifactKind.ARCHITECTURE_NOTE

    def to_dict(self) -> dict[str, Any]:
        return {
            "artifact_id": self.artifact_id,
            "title": self.title,
            "kind": self.kind.value,
            "payload": {"bullets": self.bullets},
        }

    def render(self) -> str:
        body = "\n".join(f"  - {b}" for b in self.bullets)
        return f"## Architecture notes: {self.title}\n{body}\n"


@dataclass
class DeployManifest:
    artifact_id: str
    title: str
    yaml_body: str = ""

    @property
    def kind(self) -> ArtifactKind:
        return ArtifactKind.DEPLOY_MANIFEST

    def to_dict(self) -> dict[str, Any]:
        return {"artifact_id": self.artifact_id, "title": self.title, "kind": self.kind.value, "payload": {"yaml_body": self.yaml_body}}

    def render(self) -> str:
        return f"## Deployment manifest: {self.title}\n```yaml\n{self.yaml_body.strip()}\n```\n"


@dataclass
class InteractionLog:
    artifact_id: str
    title: str
    lines: list[str] = field(default_factory=list)

    @property
    def kind(self) -> ArtifactKind:
        return ArtifactKind.INTERACTION_LOG

    def to_dict(self) -> dict[str, Any]:
        return {"artifact_id": self.artifact_id, "title": self.title, "kind": self.kind.value, "payload": {"lines": self.lines}}

    def render(self) -> str:
        log = "\n".join(self.lines)
        return f"## Service interaction log: {self.title}\n{log}\n"


@dataclass
class PolicyDoc:
    artifact_id: str
    title: str
    rules: list[str] = field(default_factory=list)

    @property
    def kind(self) -> ArtifactKind:
        return ArtifactKind.POLICY_DOC

    def to_dict(self) -> dict[str, Any]:
        return {"artifact_id": self.artifact_id, "title": self.title, "kind": self.kind.value, "payload": {"rules": self.rules}}

    def render(self) -> str:
        body = "\n".join(f"{i+1}. {r}" for i, r in enumerate(self.rules))
        return f"## Policy: {self.title}\n{body}\n"


@dataclass
class OwnershipDoc:
    artifact_id: str
    title: str
    services: list[dict[str, Any]] = field(default_factory=list)

    @property
    def kind(self) -> ArtifactKind:
        return ArtifactKind.OWNERSHIP_DOC

    def to_dict(self) -> dict[str, Any]:
        return {"artifact_id": self.artifact_id, "title": self.title, "kind": self.kind.value, "payload": {"services": self.services}}

    def render(self) -> str:
        parts = [f"## Ownership / metadata: {self.title}"]
        for s in self.services:
            tags = ", ".join(s.get("tags", []))
            allowed = ", ".join(s.get("allowed_dependencies", []))
            parts.append(f"- **{s['id']}**: {s.get('description','')}")
            if tags:
                parts.append(f"  - tags: {tags}")
            if allowed:
                parts.append(f"  - allowed dependency hints: {allowed}")
        return "\n".join(parts) + "\n"


def artifact_from_dict(d: dict[str, Any]) -> ArchitectureNote | DeployManifest | InteractionLog | PolicyDoc | OwnershipDoc:
    kind = ArtifactKind(d["kind"])
    payload = dict(d.get("payload") or {})
    if kind == ArtifactKind.ARCHITECTURE_NOTE:
        return ArchitectureNote(d["artifact_id"], d["title"], bullets=list(payload.get("bullets") or []))
    if kind == ArtifactKind.DEPLOY_MANIFEST:
        return DeployManifest(d["artifact_id"], d["title"], yaml_body=payload.get("yaml_body", ""))
    if kind == ArtifactKind.INTERACTION_LOG:
        return InteractionLog(d["artifact_id"], d["title"], lines=list(payload.get("lines") or []))
    if kind == ArtifactKind.POLICY_DOC:
        return PolicyDoc(d["artifact_id"], d["title"], rules=list(payload.get("rules") or []))
    if kind == ArtifactKind.OWNERSHIP_DOC:
        return OwnershipDoc(d["artifact_id"], d["title"], services=list(payload.get("services") or []))
    raise ValueError(f"unsupported artifact kind {kind}")


def render_artifact_dict(d: dict[str, Any]) -> str:
    return artifact_from_dict(d).render()


def manifest_from_graph(graph: ServiceGraph, service_id: str, artifact_id: str, title: str) -> DeployManifest:
    """Emit a small manifest-like YAML for one service node."""
    n = graph.get_node(service_id)
    lines = [f"service: {service_id}"]
    if n:
        lines.append(f"role: {n.node_type.value}")
        if n.metadata.get("image"):
            lines.append(f"image: {n.metadata['image']}")
    ups: list[str] = []
    queues: list[str] = []
    auth: list[str] = []
    for e in graph.neighbors_out(service_id):
        if e.edge_type == EdgeType.CALLS:
            ups.append(e.dst)
        elif e.edge_type == EdgeType.PUBLISHES_TO:
            queues.append(e.dst)
        elif e.edge_type == EdgeType.CONSUMES_FROM:
            queues.append(f"{e.dst} (consumer)")
        elif e.edge_type == EdgeType.AUTHENTICATES_WITH:
            auth.append(e.dst)
    if ups:
        lines.append("upstream_calls:")
        for u in sorted(set(ups)):
            lines.append(f"  - {u}")
    env: dict[str, str] = {}
    for e in graph.neighbors_out(service_id):
        if e.edge_type == EdgeType.READS_FROM:
            env[f"{e.dst.upper()}_RO_URI"] = f"postgres://internal/{e.dst}"
        if e.edge_type == EdgeType.WRITES_TO:
            env[f"{e.dst.upper()}_RW_URI"] = f"postgres://internal/{e.dst}"
        if e.edge_type == EdgeType.PUBLISHES_TO:
            env[f"{e.dst.upper()}_PRODUCER"] = "enabled"
    if queues:
        lines.append("queues:")
        for q in sorted(set(queues)):
            lines.append(f"  - {q}")
    if auth:
        lines.append("oidc:")
        lines.append(f"  issuer: https://internal/{auth[0]}")
    if env:
        lines.append("env:")
        for k in sorted(env.keys()):
            lines.append(f"  {k}: \"{env[k]}\"")
    body = "\n".join(lines)
    return DeployManifest(artifact_id, title, yaml_body=body)
