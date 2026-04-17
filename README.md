InfraGraph Env

A benchmark for evaluating how well agents reconstruct service dependency graphs from noisy operational artifacts.


Setup

Requires Python 3.11+.

    cd infragraph_env
    python -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    pip install -e ".[openai]"
    export PYTHONPATH=.


Run tests

    python -m pytest tests/ -q


Run a single task (simple agent, no API key needed)

    python -m infragraph.harness.run_single_task \
      --task infragraph/data/seed_tasks/task_01_ecom_baseline.json \
      --agent simple


Run a single task (frontier agent, requires OpenAI key)

    export OPENAI_API_KEY='sk-...'

    python -m infragraph.harness.run_single_task \
      --task infragraph/data/eval_frontier/task_f01_ecom.json \
      --agent frontier \
      --output output_runs/task_f01_run.json


Run all frontier eval tasks and save outputs

    python -m infragraph.harness.run_batch_eval \
      --tasks-dir infragraph/data/eval_frontier \
      --exclude-glob '*tutorial*' \
      --agent frontier \
      --output-dir output_runs/eval_frontier_full


Visualize gold vs predicted graph

    python -m infragraph.harness.visualize_run \
      --run output_runs/eval_frontier_full/task_f01_ecom_run.json \
      --out output_runs/task_f01_compare.html

Open the HTML file in a browser.


Regenerate task fixtures

    python -m infragraph.harness.export_seed_tasks
