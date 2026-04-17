"""Run one task with the simple agent or a manual tool loop."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from infragraph.agents.simple_agent import run_simple_agent
from infragraph.env import InfraGraphEnv
from infragraph.task_types import Task


def _print_header(title: str) -> None:
    print("\n" + "=" * len(title))
    print(title)
    print("=" * len(title) + "\n")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Run a single InfraGraph benchmark task")
    p.add_argument("--task", required=True, help="Path to task.json")
    p.add_argument("--agent", choices=["simple", "frontier", "none"], default="simple")
    p.add_argument("--manual", action="store_true", help="Start a tiny REPL of tool calls")
    p.add_argument(
        "--output",
        default="",
        help="Write full run result (metrics, edit_trace, model_output for frontier) to this JSON path.",
    )
    args = p.parse_args(argv)

    task = Task.load_json(args.task)
    env = InfraGraphEnv(task)

    _print_header("USER REQUEST")
    print(task.user_request)

    _print_header("ARTIFACTS (rendered)")
    for aid in task.artifact_ids:
        body = env.apply_tool("read_artifact", {"artifact_id": aid}).data["text"]
        print(body)

    if args.agent == "simple":
        _print_header("RUNNING SIMPLE AGENT")
        result = run_simple_agent(env)
    elif args.agent == "frontier":
        _print_header("RUNNING FRONTIER (OPENAI) AGENT")
        from infragraph.agents.frontier_openai_agent import run_frontier_openai_agent

        result = run_frontier_openai_agent(env)
    elif args.manual:
        _print_header("MANUAL MODE (type JSON lines: {\"tool\":..., \"args\":{...}} ; quit)")
        while True:
            line = sys.stdin.readline()
            if not line.strip():
                continue
            if line.strip().lower() in ("q", "quit", "exit"):
                break
            try:
                cmd = json.loads(line)
                res = env.apply_tool(cmd["tool"], cmd.get("args", {}))
                print(json.dumps({"ok": res.ok, "message": res.message, "data": res.data}, indent=2))
            except Exception as e:  # noqa: BLE001
                print(f"error: {e}")
        result = env.finalize()
    else:
        result = env.finalize()

    _print_header("PREDICTED GRAPH")
    print(env.working_graph.pretty_print())

    _print_header("METRICS")
    print(json.dumps({k: v for k, v in result.items() if k not in ("edit_trace", "model_output")}, indent=2))

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        record = {
            **result,
            "task_file": str(Path(args.task).resolve()),
            "task_id": task.task_id,
            "gold_graph": task.gold_graph.to_dict(),
        }
        out_path.write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")
        print(f"\nWrote full run record to {out_path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
