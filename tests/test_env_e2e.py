from infragraph.domains.analytics import analytics_blueprint
from infragraph.env import InfraGraphEnv
from infragraph.generators.task_generator import build_task_from_blueprint
from infragraph.graph import EdgeType


def test_env_tools_and_evaluate():
    bp = analytics_blueprint()
    t = build_task_from_blueprint(bp, task_id="t_e2e")
    env = InfraGraphEnv(t)
    r = env.apply_tool("list_artifacts")
    assert r.ok
    env.apply_tool("add_edge", {"src": "EventCollector", "dst": "StreamQueue", "edge_type": EdgeType.PUBLISHES_TO.value})
    fin = env.finalize()
    assert "edge_f1" in fin
    assert fin["edit_count"] >= 1
