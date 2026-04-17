"""Render ServiceGraph structures as Mermaid flowcharts."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from infragraph.graph import ServiceGraph


def graph_dict_to_mermaid(graph_dict: dict[str, Any], *, title_comment: str = "") -> str:
    """Build a Mermaid ``flowchart LR`` from a serialized graph dict."""
    g = ServiceGraph.from_dict(graph_dict)
    lines: list[str] = ["flowchart LR"]
    if title_comment:
        lines.append(f"  %% {title_comment}")
    for e in sorted(g.edges(), key=lambda x: (x.src, x.dst, x.edge_type.value)):
        src = _mermaid_node_id(e.src)
        dst = _mermaid_node_id(e.dst)
        lab = e.edge_type.value.replace("_", " ")
        lines.append(f"  {src} -->|{lab}| {dst}")
    return "\n".join(lines)


def _mermaid_node_id(node_id: str) -> str:
    """Return ``internalId["Display label"]`` so labels stay human-readable."""
    slug = "".join(c if (c.isalnum() or c == "_") else "_" for c in node_id)
    if not slug:
        slug = "node"
    if slug[0].isdigit():
        slug = "N_" + slug
    label = node_id.replace('"', "'")
    return f'{slug}["{label}"]'


def write_gold_vs_pred_html(
    *,
    out_path: Path,
    gold_mermaid: str,
    pred_mermaid: str,
    title: str = "Gold vs predicted",
    meta: dict[str, Any] | None = None,
) -> None:
    """Write a single self-contained HTML file (Mermaid from CDN) with two diagrams."""
    meta = meta or {}
    meta_json = html.escape(json.dumps(meta, indent=2))
    gold_esc = html.escape(gold_mermaid)
    pred_esc = html.escape(pred_mermaid)
    title_esc = html.escape(title)

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>{title_esc}</title>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <script>
    mermaid.initialize({{ startOnLoad: true, securityLevel: "loose", theme: "neutral" }});
  </script>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 1.5rem; max-width: 1200px; }}
    .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }}
    @media (max-width: 900px) {{ .grid {{ grid-template-columns: 1fr; }} }}
    h1 {{ font-size: 1.25rem; }}
    h2 {{ font-size: 1rem; margin-top: 0; }}
    pre.meta {{ background: #f4f4f5; padding: 1rem; overflow: auto; font-size: 0.8rem; }}
    .mermaid {{ border: 1px solid #e4e4e7; border-radius: 8px; padding: 0.5rem; min-height: 120px; }}
  </style>
</head>
<body>
  <h1>{title_esc}</h1>
  <pre class="meta">{meta_json}</pre>
  <div class="grid">
    <section>
      <h2>Gold graph</h2>
      <div class="mermaid">{gold_esc}</div>
    </section>
    <section>
      <h2>Predicted graph</h2>
      <div class="mermaid">{pred_esc}</div>
    </section>
  </div>
</body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(page, encoding="utf-8")
