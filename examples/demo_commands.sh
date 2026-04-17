#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$ROOT"
cd "$ROOT"

python -m infragraph.harness.export_seed_tasks
python -m infragraph.harness.run_single_task --task infragraph/data/seed_tasks/task_01_ecom_baseline.json --agent simple
python -m infragraph.harness.run_batch_eval --tasks-dir infragraph/data/seed_tasks
python -m infragraph.harness.run_batch_eval --tasks-dir infragraph/data/eval_frontier --exclude-glob '*tutorial*' --agent simple
