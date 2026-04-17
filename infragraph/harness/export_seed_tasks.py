"""Write example tasks with gold graphs to infragraph/data/seed_tasks/ and eval_frontier/."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from infragraph.domains import get_blueprint
from infragraph.generators.artifact_generator import ArtifactGenConfig
from infragraph.generators.difficulty import frontier_eval_artifact_config, tutorial_easy_artifact_config
from infragraph.generators.task_generator import TaskGenerationConfig, build_task_from_blueprint
from infragraph.graph import EdgeType


def export_seed_tasks(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)

    specs: list[tuple[str, str, TaskGenerationConfig]] = [
        ("task_01_ecom_baseline.json", "ecommerce", TaskGenerationConfig(seed=1, artifact=ArtifactGenConfig())),
        (
            "task_02_ecom_stale_doc.json",
            "ecommerce",
            TaskGenerationConfig(seed=2, artifact=ArtifactGenConfig(stale_note=True, omission_bullets=True)),
        ),
        (
            "task_03_ecom_soft_contradiction.json",
            "ecommerce",
            TaskGenerationConfig(seed=3, artifact=ArtifactGenConfig(soft_contradiction=True, distractor_bullets=True)),
        ),
        (
            "task_04_ecom_partial_initial.json",
            "ecommerce",
            TaskGenerationConfig(seed=4, artifact=ArtifactGenConfig(), partial_initial=True, difficulty="medium"),
        ),
        ("task_05_pay_baseline.json", "payments", TaskGenerationConfig(seed=10, artifact=ArtifactGenConfig())),
        (
            "task_06_pay_manifest_noise.json",
            "payments",
            TaskGenerationConfig(
                seed=11,
                artifact=ArtifactGenConfig(manifest_paraphrase=True, manifest_omission=True),
                difficulty="medium",
            ),
        ),
        (
            "task_07_pay_stale.json",
            "payments",
            TaskGenerationConfig(seed=12, artifact=ArtifactGenConfig(stale_note=True, omission_bullets=True)),
        ),
        ("task_08_analytics_baseline.json", "analytics", TaskGenerationConfig(seed=20, artifact=ArtifactGenConfig())),
        (
            "task_09_analytics_logs_onlyish.json",
            "analytics",
            TaskGenerationConfig(
                seed=21,
                artifact=ArtifactGenConfig(include_architecture=False, include_policy=True),
                difficulty="hard",
            ),
        ),
        (
            "task_10_analytics_hard.json",
            "analytics",
            TaskGenerationConfig(
                seed=22,
                artifact=ArtifactGenConfig(
                    omission_bullets=True,
                    manifest_omission=True,
                    distractor_bullets=True,
                ),
                difficulty="hard",
            ),
        ),
        (
            "task_11_ecom_heavy_omission.json",
            "ecommerce",
            TaskGenerationConfig(
                seed=5,
                artifact=ArtifactGenConfig(omission_bullets=True, manifest_omission=True, include_logs=True),
                difficulty="hard",
            ),
        ),
    ]

    for fname, domain, cfg in specs:
        bp = get_blueprint(domain)
        t = build_task_from_blueprint(bp, task_id=fname.replace(".json", ""), cfg=cfg)
        (root / fname).write_text(json.dumps(t.to_json_dict(include_gold=True), indent=2), encoding="utf-8")
        print("wrote", root / fname)


def export_eval_frontier(root: Path) -> None:
    """Strict frontier split: sparse evidence + decoy initial edges; target ~10–50% success."""
    root.mkdir(parents=True, exist_ok=True)
    fe = frontier_eval_artifact_config()

    def fe_calls_only() -> ArtifactGenConfig:
        return replace(fe, log_only_edge_types=(EdgeType.CALLS,), log_edge_fraction=0.34, log_max_lines=3)

    def fe_queue_only_logs() -> ArtifactGenConfig:
        return replace(
            fe,
            log_only_edge_types=(EdgeType.PUBLISHES_TO, EdgeType.CONSUMES_FROM),
            log_edge_fraction=0.48,
            log_max_lines=4,
        )

    def fe_no_arch() -> ArtifactGenConfig:
        return replace(fe, include_architecture=False)

    def fe_no_logs() -> ArtifactGenConfig:
        return replace(fe, include_logs=False)

    # Mostly one decoy (faster cleanup); two decoys only on the hardest rows to keep variance.
    d1, d2 = 1, 2
    rows: list[tuple[str, str, TaskGenerationConfig]] = [
        ("task_f01_ecom.json", "ecommerce", TaskGenerationConfig(seed=101, artifact=fe, decoy_initial_edges=d1, difficulty="frontier")),
        (
            "task_f02_ecom.json",
            "ecommerce",
            TaskGenerationConfig(seed=102, artifact=fe_calls_only(), partial_initial=True, decoy_initial_edges=d2, difficulty="frontier"),
        ),
        ("task_f03_ecom.json", "ecommerce", TaskGenerationConfig(seed=103, artifact=fe_no_arch(), decoy_initial_edges=d1, difficulty="frontier")),
        ("task_f04_pay.json", "payments", TaskGenerationConfig(seed=201, artifact=fe_queue_only_logs(), decoy_initial_edges=d1, difficulty="frontier")),
        ("task_f05_pay.json", "payments", TaskGenerationConfig(seed=202, artifact=fe, partial_initial=True, decoy_initial_edges=d1, difficulty="frontier")),
        ("task_f06_pay.json", "payments", TaskGenerationConfig(seed=203, artifact=fe_no_logs(), decoy_initial_edges=d2, difficulty="frontier")),
        ("task_f07_analytics.json", "analytics", TaskGenerationConfig(seed=301, artifact=fe_calls_only(), decoy_initial_edges=d1, difficulty="frontier")),
        ("task_f08_analytics.json", "analytics", TaskGenerationConfig(seed=302, artifact=fe_no_arch(), decoy_initial_edges=d1, difficulty="frontier")),
        (
            "task_f09_analytics.json",
            "analytics",
            TaskGenerationConfig(seed=303, artifact=fe_queue_only_logs(), partial_initial=True, decoy_initial_edges=d1, difficulty="frontier"),
        ),
        ("task_f10_ecom.json", "ecommerce", TaskGenerationConfig(seed=104, artifact=fe_no_logs(), decoy_initial_edges=d2, difficulty="frontier")),
        ("task_f11_pay.json", "payments", TaskGenerationConfig(seed=204, artifact=fe_calls_only(), decoy_initial_edges=d1, difficulty="frontier")),
        (
            "task_f12_tutorial_easy.json",
            "ecommerce",
            TaskGenerationConfig(seed=999, artifact=tutorial_easy_artifact_config(), decoy_initial_edges=0, difficulty="tutorial"),
        ),
    ]
    for fname, domain, cfg in rows:
        bp = get_blueprint(domain)
        t = build_task_from_blueprint(bp, task_id=fname.replace(".json", ""), cfg=cfg)
        (root / fname).write_text(json.dumps(t.to_json_dict(include_gold=True), indent=2), encoding="utf-8")
        print("wrote", root / fname)


def main() -> None:
    base = Path(__file__).resolve().parents[1] / "data"
    export_seed_tasks(base / "seed_tasks")
    export_eval_frontier(base / "eval_frontier")


if __name__ == "__main__":
    main()
