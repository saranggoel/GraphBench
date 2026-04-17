from infragraph.artifacts import ArchitectureNote, artifact_from_dict


def test_architecture_note_roundtrip_dict():
    a = ArchitectureNote("a1", "t", bullets=["x calls y"])
    d = a.to_dict()
    b = artifact_from_dict(d)
    assert b.render().startswith("## Architecture")
