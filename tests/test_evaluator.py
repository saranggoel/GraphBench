from infragraph.constraint_loader import instantiate_constraints
from infragraph.domains.ecommerce import ecommerce_blueprint
from infragraph.evaluator import evaluate_prediction
from infragraph.graph import ServiceGraph


def test_evaluator_perfect_match():
    bp = ecommerce_blueprint()
    cs = instantiate_constraints(bp.constraint_specs)
    rep = evaluate_prediction(bp.gold, bp.gold, cs, edit_count=3)
    assert rep.edge_f1 == 1.0
    assert rep.constraints_passed
