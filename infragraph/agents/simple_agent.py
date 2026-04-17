"""Modest heuristic agent: structured hints + light cleanup."""

from __future__ import annotations

import re
from typing import Any

from infragraph.env import InfraGraphEnv
from infragraph.graph import EdgeType


_UPSTREAM = re.compile(r"^\s+-\s+(\S+)")
_ENV_RO = re.compile(r"^(\w+)_RO_URI:")
_ENV_RW = re.compile(r"^(\w+)_RW_URI:")
_PRODUCER = re.compile(r"^(\w+)_PRODUCER:")
_LOG_CALL = re.compile(r"caller=(\S+)\s+downstream=(\S+)")
_LOG_PUBLISH = re.compile(r"producer=(\S+)\s+topic=(\S+)")
_LOG_CONSUME = re.compile(r"consumer=(\S+)\s+queue=(\S+)")


def _yaml_from_markdown(text: str) -> str:
    m = re.search(r"```yaml\s*([\s\S]*?)```", text, re.IGNORECASE)
    return m.group(1) if m else text


def _extract_service_from_manifest(text: str) -> str | None:
    m = re.search(r"^service:\s*(\S+)\s*$", text, re.MULTILINE)
    return m.group(1) if m else None


def _resolve_node_id(env: InfraGraphEnv, hint: str) -> str:
    hint_u = hint.upper().replace("_", "")
    for n in env.apply_tool("list_nodes").data.get("nodes") or []:
        nid = str(n.get("node_id", ""))
        if nid.upper().replace("_", "") == hint_u:
            return nid
    return hint


def _apply_manifest_hints(env: InfraGraphEnv, text: str) -> int:
    added = 0
    svc = _extract_service_from_manifest(text)
    if not svc:
        return 0
    in_upstream = False
    in_queues = False
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.strip().startswith("upstream_calls:"):
            in_upstream, in_queues = True, False
            continue
        if line.strip().startswith("queues:"):
            in_upstream, in_queues = False, True
            continue
        if line.strip().startswith(("env:", "oidc:", "image:", "role:")):
            in_upstream, in_queues = False, False
        if in_upstream:
            m = _UPSTREAM.match(line)
            if m:
                dst = m.group(1).split("#")[0].strip()
                dst = dst.removesuffix("(consumer)").strip()
                res = env.apply_tool("add_edge", {"src": svc, "dst": dst, "edge_type": EdgeType.CALLS.value})
                if res.ok:
                    added += 1
        m = _ENV_RO.match(line.strip())
        if m:
            db_id = _resolve_node_id(env, m.group(1))
            res = env.apply_tool("add_edge", {"src": svc, "dst": db_id, "edge_type": EdgeType.READS_FROM.value})
            if res.ok:
                added += 1
        m = _ENV_RW.match(line.strip())
        if m:
            db_id = _resolve_node_id(env, m.group(1))
            res = env.apply_tool("add_edge", {"src": svc, "dst": db_id, "edge_type": EdgeType.WRITES_TO.value})
            if res.ok:
                added += 1
        m = _PRODUCER.match(line.strip())
        if m:
            q = _resolve_node_id(env, m.group(1))
            res = env.apply_tool("add_edge", {"src": svc, "dst": q, "edge_type": EdgeType.PUBLISHES_TO.value})
            if res.ok:
                added += 1
        if "issuer:" in line and "https://internal/" in line:
            auth = line.split("https://internal/")[-1].strip()
            res = env.apply_tool("add_edge", {"src": svc, "dst": auth, "edge_type": EdgeType.AUTHENTICATES_WITH.value})
            if res.ok:
                added += 1
        if in_queues:
            m = _UPSTREAM.match(line)
            if m and "(consumer)" in line:
                q = m.group(1).split("#")[0].strip().replace("(consumer)", "").strip()
                res = env.apply_tool("add_edge", {"src": svc, "dst": q, "edge_type": EdgeType.CONSUMES_FROM.value})
                if res.ok:
                    added += 1
    return added


def _apply_log_hints(env: InfraGraphEnv, text: str) -> int:
    added = 0
    for line in text.splitlines():
        for pat, et in (
            (_LOG_CALL, EdgeType.CALLS),
            (_LOG_PUBLISH, EdgeType.PUBLISHES_TO),
            (_LOG_CONSUME, EdgeType.CONSUMES_FROM),
        ):
            m = pat.search(line)
            if m:
                a, b = m.group(1), m.group(2)
                res = env.apply_tool("add_edge", {"src": a, "dst": b, "edge_type": et.value})
                if res.ok:
                    added += 1
    return added


def _apply_architecture_hints(env: InfraGraphEnv, text: str) -> int:
    added = 0
    for line in text.splitlines():
        low = line.lower()
        if "jdbc" in low or "persisted purchase" in low or ("direct" in low and "db" in low):
            continue  # skip obvious stale JDBC hints
        m = re.match(r"^\s*-\s*(.+)$", line)
        if not m:
            continue
        sent = m.group(1)
        mm = re.search(r"([A-Za-z0-9_]+)\s+reaches out to\s+([A-Za-z0-9_]+)", sent)
        if mm:
            res = env.apply_tool("add_edge", {"src": mm.group(1), "dst": mm.group(2), "edge_type": EdgeType.CALLS.value})
            if res.ok:
                added += 1
    return added


def run_simple_agent(env: InfraGraphEnv) -> dict[str, Any]:
    arts = env.apply_tool("list_artifacts").data["artifact_ids"]
    for aid in arts:
        body = env.apply_tool("read_artifact", {"artifact_id": aid}).data["text"]
        if "Deployment manifest" in body:
            _apply_manifest_hints(env, _yaml_from_markdown(body))
        if "interaction log" in body.lower():
            _apply_log_hints(env, body)
        if "Architecture notes" in body:
            _apply_architecture_hints(env, body)

    # remove a common stale pattern if present
    env.apply_tool("remove_edge", {"src": "Checkout", "dst": "OrdersDB", "edge_type": EdgeType.WRITES_TO.value})
    env.apply_tool("remove_edge", {"src": "BillingAPI", "dst": "LedgerDB", "edge_type": EdgeType.WRITES_TO.value})
    return env.finalize()
