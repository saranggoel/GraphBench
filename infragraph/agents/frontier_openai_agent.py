"""Frontier agent using OpenAI tool calling + InfraGraphEnv (set OPENAI_API_KEY)."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any

from infragraph.agents.openai_resilience import call_with_resilient_retries
from infragraph.env import InfraGraphEnv

try:
    from openai import OpenAI
except ImportError as e:  # pragma: no cover - optional dependency
    OpenAI = None  # type: ignore[misc, assignment]
    _IMPORT_ERROR = e
else:
    _IMPORT_ERROR = None

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None  # type: ignore[assignment]


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {"type": "function", "function": {"name": "list_artifacts", "description": "List artifact ids.", "parameters": {"type": "object", "properties": {}}}},
    {
        "type": "function",
        "function": {
            "name": "read_artifact",
            "description": "Read one artifact by id.",
            "parameters": {
                "type": "object",
                "properties": {"artifact_id": {"type": "string"}},
                "required": ["artifact_id"],
            },
        },
    },
    {"type": "function", "function": {"name": "list_nodes", "description": "List graph nodes.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "view_current_graph", "description": "Pretty-print working graph.", "parameters": {"type": "object", "properties": {}}}},
    {
        "type": "function",
        "function": {
            "name": "add_edge",
            "description": "Add a typed directed edge between existing nodes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "src": {"type": "string"},
                    "dst": {"type": "string"},
                    "edge_type": {
                        "type": "string",
                        "enum": [
                            "calls",
                            "reads_from",
                            "writes_to",
                            "publishes_to",
                            "consumes_from",
                            "authenticates_with",
                        ],
                    },
                },
                "required": ["src", "dst", "edge_type"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remove_edge",
            "description": "Remove edge(s) between src and dst; optional edge_type.",
            "parameters": {
                "type": "object",
                "properties": {
                    "src": {"type": "string"},
                    "dst": {"type": "string"},
                    "edge_type": {"type": "string"},
                },
                "required": ["src", "dst"],
            },
        },
    },
    {"type": "function", "function": {"name": "list_constraints", "description": "List serialized constraint specs.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "check_constraints", "description": "Evaluate constraints on working graph.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "validate_graph", "description": "Structural validation.", "parameters": {"type": "object", "properties": {}}}},
    {
        "type": "function",
        "function": {
            "name": "reset_graph",
            "description": "Reset working graph to task initial state.",
            "parameters": {"type": "object", "properties": {"to_initial": {"type": "boolean", "default": True}}},
        },
    },
    {"type": "function", "function": {"name": "list_node_metadata", "description": "Metadata map for nodes.", "parameters": {"type": "object", "properties": {}}}},
    {
        "type": "function",
        "function": {
            "name": "describe_node",
            "description": "Describe a node by id.",
            "parameters": {"type": "object", "properties": {"node_id": {"type": "string"}}, "required": ["node_id"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "explain_violations",
            "description": "List current constraint violations.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


@dataclass
class FrontierOpenAIConfig:
    """
    Agent loop settings.

    Retries/backoff: OPENAI_MAX_RETRIES, OPENAI_RETRY_BASE_SEC, OPENAI_RETRY_MAX_SEC.
    ``store_full_messages``: if True, attach full OpenAI ``messages`` to ``model_output`` (large).
    Default False; can enable with env OPENAI_STORE_FULL_MESSAGES=1.
    """

    model: str | None = None
    max_steps: int = 36
    temperature: float = 0.2
    store_full_messages: bool = False


def _truncate_tool_json(text: str) -> str:
    max_chars = int(os.environ.get("OPENAI_TOOL_RESULT_MAX_CHARS", "14000"))
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n... [truncated for TPM; raise OPENAI_TOOL_RESULT_MAX_CHARS if needed]"


def _truncate_for_storage(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n... [truncated at {max_chars} chars for storage]"


def _step_pace() -> None:
    sec = float(os.environ.get("OPENAI_STEP_PACING_SEC", "0.85"))
    if sec > 0:
        time.sleep(sec)


def _load_key() -> str:
    if load_dotenv:
        load_dotenv()
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Export it in your shell or add it to a .env file "
            "(see .env.example). Never commit real keys."
        )
    return key


def run_frontier_openai_agent(env: InfraGraphEnv, cfg: FrontierOpenAIConfig | None = None) -> dict[str, Any]:
    if OpenAI is None:
        raise RuntimeError(
            "openai package is not installed. Run: pip install openai"
        ) from _IMPORT_ERROR

    cfg = cfg or FrontierOpenAIConfig()
    cfg.store_full_messages = cfg.store_full_messages or os.environ.get("OPENAI_STORE_FULL_MESSAGES", "").lower() in (
        "1",
        "true",
        "yes",
    )
    model = cfg.model or os.environ.get("OPENAI_MODEL", "gpt-4o")
    client = OpenAI(api_key=_load_key())
    task = env.task
    store_tool_cap = int(os.environ.get("OPENAI_STORE_TOOL_RESULT_MAX_CHARS", "48000"))

    system = (
        "You are an infrastructure analyst. Reconstruct the service dependency graph using only tools. "
        "The gold graph is hidden. You must add/remove edges until constraints pass and the graph matches "
        "the evidence. Prefer queue-mediated and auth-gated patterns when policy conflicts with a direct edge. "
        "When satisfied, call check_constraints and stop using tools."
    )
    user = (
        f"{task.user_request}\n\n"
        f"Domain: {task.domain}\n"
        f"Difficulty hint: {task.difficulty or 'unspecified'}\n"
        "Use tools to read artifacts and edit the graph. Edge types: "
        "calls, reads_from, writes_to, publishes_to, consumes_from, authenticates_with."
    )
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    turns: list[dict[str, Any]] = []

    for turn_idx in range(cfg.max_steps):
        resp = call_with_resilient_retries(
            lambda: client.chat.completions.create(
                model=model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                temperature=cfg.temperature,
            ),
            label="chat.completions.create",
        )
        msg = resp.choices[0].message
        turn: dict[str, Any] = {
            "turn_index": turn_idx,
            "api_response_id": getattr(resp, "id", None),
            "model": model,
            "finish_reason": getattr(resp.choices[0], "finish_reason", None),
            "assistant_text": msg.content,
            "tool_calls": [],
            "tool_results": [],
        }
        if not getattr(msg, "tool_calls", None):
            messages.append({"role": "assistant", "content": msg.content or ""})
            turns.append(turn)
            break
        for tc in msg.tool_calls:
            turn["tool_calls"].append(
                {
                    "id": tc.id,
                    "name": tc.function.name,
                    "arguments_raw": tc.function.arguments or "{}",
                }
            )
        messages.append(
            {
                "role": "assistant",
                "content": msg.content or None,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments or "{}"},
                    }
                    for tc in msg.tool_calls
                ],
            }
        )
        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            tr = env.apply_tool(name, args)
            payload = {"ok": tr.ok, "message": tr.message, "data": tr.data}
            body = _truncate_tool_json(json.dumps(payload, default=str))
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": body})
            turn["tool_results"].append(
                {
                    "tool_call_id": tc.id,
                    "tool": name,
                    "arguments": args,
                    "ok": tr.ok,
                    "message": tr.message,
                    "result_json": _truncate_for_storage(body, store_tool_cap),
                }
            )
        turns.append(turn)

        _step_pace()

    out = env.finalize()
    model_output: dict[str, Any] = {
        "model": model,
        "temperature": cfg.temperature,
        "system_prompt": system,
        "user_prompt": user,
        "turns": turns,
        "final_graph": env.working_graph.to_dict(),
        "final_graph_text": env.working_graph.pretty_print(),
    }
    if cfg.store_full_messages:
        model_output["openai_messages"] = messages
    out["model_output"] = model_output
    return out
