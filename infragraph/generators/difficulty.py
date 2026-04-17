"""
Preset artifact-generation profiles.

The ``frontier_eval`` preset is tuned for **~10–50% strict success** (exact graph +
constraints) on capable frontier models when combined with **decoy initial
edges** and ``eval_frontier`` export variants. Re-measure with your key:

``python -m infragraph.harness.run_batch_eval --agent frontier
--tasks-dir infragraph/data/eval_frontier --exclude-glob '*tutorial*'``.
"""

from __future__ import annotations

from infragraph.generators.artifact_generator import ArtifactGenConfig


def frontier_eval_artifact_config() -> ArtifactGenConfig:
    """Sparse, vague artifacts; pair with ``decoy_initial_edges`` in task export."""
    return ArtifactGenConfig(
        include_architecture=True,
        include_manifests=True,
        include_logs=True,
        include_policy=True,
        include_ownership=True,
        architecture_vague=True,
        architecture_extra_omissions=1,
        stale_note=True,
        soft_contradiction=True,
        omission_bullets=True,
        distractor_bullets=True,
        manifest_paraphrase=True,
        manifest_omission=True,
        manifest_upstream_omit_probability=0.69,
        manifest_env_omit_probability=0.58,
        manifest_service_coverage=0.58,
        log_edge_fraction=0.38,
        log_max_lines=4,
    )


def tutorial_easy_artifact_config() -> ArtifactGenConfig:
    """One or two easy tasks for smoke tests / teaching."""
    return ArtifactGenConfig()
