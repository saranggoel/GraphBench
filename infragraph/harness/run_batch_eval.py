"""Evaluate an agent across a directory of task JSON files."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import time
from pathlib import Path
from typing import Any

from infragraph.agents.simple_agent import run_simple_agent
from infragraph.env import InfraGraphEnv
from infragraph.task_types import Task


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Batch-evaluate tasks in a folder")
    p.add_argument("--tasks-dir", required=True, help="Directory containing task.json files")
    p.add_argument("--agent", choices=["simple", "frontier"], default="simple")
    p.add_argument(
        "--exclude-glob",
        default="",
        help="Skip task files matching this glob (e.g. '*tutorial*' to exclude easy smoke tasks).",
    )
    p.add_argument(
        "--sleep-between-tasks",
        type=float,
        default=None,
        help="Seconds to pause between tasks when using --agent frontier (reduces TPM bursts). "
        "Default: OPENAI_BATCH_SLEEP_SEC or 6.0 for frontier, 0 otherwise.",
    )
    p.add_argument(
        "--output-dir",
        default="",
        help="If set, write one JSON per task (<task_stem>_run.json) plus summary.json (includes frontier model_output).",
    )
    args = p.parse_args(argv)

    paths = sorted(Path(args.tasks_dir).glob("*.json"))
    if args.exclude_glob:
        paths = [p for p in paths if not fnmatch.fnmatch(p.name, args.exclude_glob)]
    if not paths:
        print("no json tasks found")
        return 1

    successes = 0
    exact_graph_matches = 0
    precisions, recalls, f1s = [], [], []
    constraint_ok = 0
    edit_counts = []
    per_task_records: list[dict[str, Any]] = []

    out_root = Path(args.output_dir) if args.output_dir else None
    if out_root is not None:
        out_root.mkdir(parents=True, exist_ok=True)

    sleep_between = args.sleep_between_tasks
    if sleep_between is None:
        sleep_between = float(
            os.environ.get(
                "OPENAI_BATCH_SLEEP_SEC",
                "6.0" if args.agent == "frontier" else "0",
            )
        )

    for i, path in enumerate(paths):
        task = Task.load_json(str(path))
        env = InfraGraphEnv(task)
        if args.agent == "simple":
            res = run_simple_agent(env)
        elif args.agent == "frontier":
            from infragraph.agents.frontier_openai_agent import run_frontier_openai_agent

            res = run_frontier_openai_agent(env)
        else:
            res = env.finalize()
        if res["success"]:
            successes += 1
        if res.get("exact_match"):
            exact_graph_matches += 1
        precisions.append(res["edge_precision"])
        recalls.append(res["edge_recall"])
        f1s.append(res["edge_f1"])
        if res["constraints_passed"]:
            constraint_ok += 1
        edit_counts.append(res["edit_count"])

        if out_root is not None:
            run_path = out_root / f"{path.stem}_run.json"
            record = {
                **res,
                "task_file": str(path.resolve()),
                "task_id": task.task_id,
                "gold_graph": task.gold_graph.to_dict(),
            }
            run_path.write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")
            per_task_records.append(
                {
                    "task_path": str(path),
                    "task_id": task.task_id,
                    "run_json": str(run_path.resolve()),
                    "success": res["success"],
                    "exact_match": res.get("exact_match"),
                    "edge_f1": res["edge_f1"],
                    "constraints_passed": res["constraints_passed"],
                    "edit_count": res["edit_count"],
                }
            )

        if args.agent == "frontier" and sleep_between > 0 and i < len(paths) - 1:
            time.sleep(sleep_between)

    n = len(paths)
    print(json.dumps({"tasks": n, "paths": [str(p) for p in paths]}, indent=2))
    print(
        json.dumps(
            {
                "strict_success_rate": successes / n,
                "exact_graph_match_rate": exact_graph_matches / n,
                "exact_match_rate": successes / n,
                "avg_edge_precision": sum(precisions) / n,
                "avg_edge_recall": sum(recalls) / n,
                "avg_edge_f1": sum(f1s) / n,
                "constraint_satisfaction_rate": constraint_ok / n,
                "avg_edit_count": sum(edit_counts) / n,
            },
            indent=2,
        )
    )

    if out_root is not None:
        summary = {
            "tasks": n,
            "paths": [str(p) for p in paths],
            "strict_success_rate": successes / n,
            "exact_graph_match_rate": exact_graph_matches / n,
            "avg_edge_f1": sum(f1s) / n,
            "constraint_satisfaction_rate": constraint_ok / n,
            "per_task": per_task_records,
        }
        (out_root / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps({"wrote_run_dir": str(out_root.resolve())}, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
