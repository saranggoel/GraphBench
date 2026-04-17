import json
from pathlib import Path

from infragraph.domains.payments import payments_blueprint
from infragraph.generators.task_generator import build_task_from_blueprint
from infragraph.task_types import Task


def test_task_json_roundtrip(tmp_path: Path):
    bp = payments_blueprint()
    t = build_task_from_blueprint(bp, task_id="t_roundtrip")
    p = tmp_path / "task.json"
    p.write_text(json.dumps(t.to_json_dict(include_gold=True)), encoding="utf-8")
    t2 = Task.load_json(str(p))
    assert t2.task_id == t.task_id
    assert t2.gold_graph.edge_set() == t.gold_graph.edge_set()
