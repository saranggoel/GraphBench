import random

from infragraph.domains.ecommerce import ecommerce_blueprint
from infragraph.generators.artifact_generator import ArtifactGenConfig, build_default_artifacts


def test_build_default_artifacts_smoke():
    bp = ecommerce_blueprint()
    arts = build_default_artifacts(bp, ArtifactGenConfig(), random.Random(0))
    kinds = {a["kind"] for a in arts}
    assert "architecture_note" in kinds
    assert "deploy_manifest" in kinds
