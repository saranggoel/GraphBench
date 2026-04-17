"""Noise models for artifacts (omission, stale, paraphrase, contradiction, distractors)."""

from __future__ import annotations

import random
import re
from typing import Any


def omit_random_bullet(bullets: list[str], rng: random.Random) -> list[str]:
    if len(bullets) <= 1:
        return list(bullets)
    i = rng.randrange(len(bullets))
    return [b for j, b in enumerate(bullets) if j != i]


def stale_dependency_bullet(service_a: str, service_b: str, rng: random.Random) -> str:
    templates = [
        f"{service_a} synchronously persisted purchase state directly to {service_b} (legacy path, pre-queue migration).",
        f"Historical note: {service_a} used to open a direct JDBC pool to {service_b}.",
    ]
    return rng.choice(templates)


def paraphrase_calls(src: str, dst: str, rng: random.Random) -> str:
    templates = [
        f"{src} routinely reaches out to {dst} during request handling.",
        f"Runtime telemetry shows frequent RPC-style traffic {src} → {dst}.",
        f"{dst} is on the hot path for {src} user journeys.",
    ]
    return rng.choice(templates)


def soft_contradiction_note(direct_from: str, direct_to: str, mediator: str) -> str:
    return (
        f"Conflicting sources: some dashboards imply {direct_from} may call {direct_to} directly, "
        f"but operational policy mandates mediation/authentication via {mediator} for that class of dependency."
    )


def distractor_infra_line() -> str:
    return "Unrelated: team uses Datadog monitors on CPU saturation for the shared k8s node pool."


def inject_distractor_bullets(bullets: list[str], rng: random.Random, k: int = 1) -> list[str]:
    out = list(bullets)
    for _ in range(k):
        out.append(distractor_infra_line())
    rng.shuffle(out)
    return out


def paraphrase_yaml_line(line: str, rng: random.Random) -> str:
    """Light paraphrase for manifest lines containing 'upstream_calls'."""
    m = re.match(r"^(\s*-\s+)(.+)$", line)
    if not m:
        return line
    prefix, name = m.groups()
    variants = [
        f"{prefix}{name}  # primary upstream",
        f"{prefix}{name}  # latency-sensitive partner",
    ]
    return rng.choice(variants)


def maybe_corrupt_manifest_yaml(yaml_text: str, rng: random.Random, p: float = 0.25) -> str:
    lines = yaml_text.splitlines()
    out: list[str] = []
    for ln in lines:
        if rng.random() < p and "upstream_calls:" not in ln and ln.strip().startswith("- "):
            out.append(paraphrase_yaml_line(ln, rng))
        else:
            out.append(ln)
    return "\n".join(out)


def strip_upstream_calls_section(yaml_text: str) -> str:
    """Remove the entire upstream_calls: block from a small manifest YAML."""
    lines = yaml_text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        if lines[i].strip().startswith("upstream_calls:"):
            i += 1
            while i < len(lines) and lines[i].startswith("  "):
                i += 1
            continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


def strip_env_section_partial(yaml_text: str, rng: random.Random, drop_fraction: float) -> str:
    """Randomly drop env: child lines with probability ``drop_fraction``."""
    lines = yaml_text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        if lines[i].strip() != "env:":
            out.append(lines[i])
            i += 1
            continue
        header = lines[i]
        i += 1
        kept: list[str] = []
        while i < len(lines) and lines[i].startswith("  ") and ":" in lines[i]:
            if rng.random() >= drop_fraction:
                kept.append(lines[i])
            i += 1
        if kept:
            out.append(header)
            out.extend(kept)
        # else: drop empty env block entirely
    return "\n".join(out)


def vague_call_hint(src: str, dst: str, rng: random.Random) -> str:
    """Names endpoints but avoids the simple_agent 'reaches out to' pattern."""
    templates = [
        f"Dependency inventory (informal): {src} ↔ {dst} appears in latency review packets.",
        f"SLO workshop notes mention coordinated request fan-out involving {src} and {dst}.",
        f"On-call runbooks still reference pairing between {src} and {dst} for degraded-mode behavior.",
    ]
    return rng.choice(templates)


def vague_publish_hint(src: str, dst: str, rng: random.Random) -> str:
    return rng.choice(
        [
            f"Asynchronous handoff: {src} hands off work items toward {dst}-backed processing.",
            f"{src} stages outbound work that materializes on {dst} (async path).",
        ]
    )


def vague_consume_hint(src: str, dst: str, rng: random.Random) -> str:
    return rng.choice(
        [
            f"{src} is responsible for draining backlog associated with {dst}.",
            f"Consumer group ownership: {src} pulls from {dst} partitions during peak.",
        ]
    )


def vague_write_hint(src: str, dst: str, rng: random.Random) -> str:
    return rng.choice(
        [
            f"Durable state for {src} flows lands in {dst} (operational runbook wording).",
            f"{src} participates in persistence paths touching {dst}.",
        ]
    )


def vague_auth_hint(src: str, dst: str, rng: random.Random) -> str:
    return rng.choice(
        [
            f"{src} integrates with org identity via {dst} (token exchange).",
            f"AuthN path: {src} relies on {dst} for credential validation.",
        ]
    )


def strip_one_upstream_block(yaml_text: str, rng: random.Random) -> str:
    """Omission: remove a random upstream_calls entry line."""
    lines = yaml_text.splitlines()
    idxs: list[int] = []
    in_upstream = False
    for i, ln in enumerate(lines):
        if ln.strip().startswith("upstream_calls:"):
            in_upstream = True
            continue
        if in_upstream:
            if re.match(r"^\s+-\s+\S", ln):
                idxs.append(i)
            elif ln.strip() and not ln.startswith("  "):
                in_upstream = False
    if not idxs:
        return yaml_text
    j = rng.choice(idxs)
    return "\n".join(lines[k] for k in range(len(lines)) if k != j)
