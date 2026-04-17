import random

from infragraph.generators import noise as nz


def test_strip_upstream_calls_section():
    y = "service: A\nupstream_calls:\n  - B\n  - C\nqueues:\n  - Q\n"
    out = nz.strip_upstream_calls_section(y)
    assert "upstream_calls" not in out
    assert "service: A" in out
    assert "queues:" in out


def test_strip_env_section_partial():
    y = "service: A\nenv:\n  X_RO_URI: \"u1\"\n  Y_RW_URI: \"u2\"\n"
    rng = random.Random(0)
    out = nz.strip_env_section_partial(y, rng, drop_fraction=0.5)
    assert "env:" in out or "RO_URI" in out or "RW_URI" in out
