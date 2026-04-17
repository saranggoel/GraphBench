"""Build an HTML comparison (Mermaid) from a saved run JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from infragraph.task_types import Task
from infragraph.viz.mermaid import graph_dict_to_mermaid, write_gold_vs_pred_html


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Visualize gold vs predicted graph from a run JSON")
    p.add_argument("--run", required=True, help="Path to *_run.json or run output from --output")
    p.add_argument("--task", default="", help="Task JSON if run file has no gold_graph embedded")
    p.add_argument(
        "--out",
        default="",
        help="Output .html path (default: same stem as --run with .html suffix)",
    )
    args = p.parse_args(argv)

    run_path = Path(args.run)
    data = json.loads(run_path.read_text(encoding="utf-8"))

    gold = data.get("gold_graph")
    task_file = data.get("task_file", "")
    if gold is None and args.task:
        gold = Task.load_json(args.task).gold_graph.to_dict()
    elif gold is None and task_file:
        gold = Task.load_json(task_file).gold_graph.to_dict()
    if gold is None:
        print("No gold_graph in run file; pass --task path/to/task.json", file=__import__("sys").stderr)
        return 1

    mo = data.get("model_output") or {}
    pred = mo.get("final_graph")
    if pred is None:
        print("No model_output.final_graph in run file (need frontier --output)", file=__import__("sys").stderr)
        return 1

    out = Path(args.out) if args.out else run_path.with_suffix(".html")
    tid = data.get("task_id", run_path.stem)
    gold_m = graph_dict_to_mermaid(gold, title_comment=f"gold {tid}")
    pred_m = graph_dict_to_mermaid(pred, title_comment=f"predicted {tid}")

    write_gold_vs_pred_html(
        out_path=out,
        gold_mermaid=gold_m,
        pred_mermaid=pred_m,
        title=f"InfraGraph: gold vs predicted ({tid})",
        meta={
            "task_id": tid,
            "success": data.get("success"),
            "edge_f1": data.get("edge_f1"),
            "constraints_passed": data.get("constraints_passed"),
            "run_file": str(run_path.resolve()),
        },
    )
    print(out.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
