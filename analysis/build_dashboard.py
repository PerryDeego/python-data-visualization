#!/usr/bin/env python3
"""
Build the standalone NCC executive dashboard.

The output is a single HTML file with Plotly.js, the cleaned records and all
dashboard logic embedded, so it can be opened directly or shared offline.

Run after analysis/ncc_pipeline.py:
    .venv/bin/python analysis/build_dashboard.py
"""

from __future__ import annotations

import json
from pathlib import Path

from plotly.offline import get_plotlyjs

BASE = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "dashboard_assets"
METRICS_FILE = BASE / "data" / "ncc_metrics.json"
OUTPUT_FILE = BASE / "dashboard" / "ncc_executive_dashboard.html"

TEMPLATE = (ASSETS / "template.html").read_text(encoding="utf-8")
CSS = (ASSETS / "dashboard.css").read_text(encoding="utf-8")
JS = (ASSETS / "dashboard.js").read_text(encoding="utf-8")


def compact_json(value) -> str:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    # Prevent a contract description from prematurely closing the script tag.
    return payload.replace("</", "<\\/")


def main() -> None:
    metrics = json.loads(METRICS_FILE.read_text(encoding="utf-8"))
    summary = metrics["summary"]
    records = metrics.pop("records")

    html = TEMPLATE
    replacements = {
        "{{CSS}}": CSS,
        "{{JS}}": JS,
        "{{DATA}}": compact_json(records),
        "{{META}}": compact_json(metrics),
        "{{PLOTLY_JS}}": get_plotlyjs(),
        "{{TOTAL_VALUE}}": f"J${summary['total_value_jmd_bn']:.1f}B",
        "{{CONTRACTS}}": f"{summary['contracts']:,}",
        "{{AGENCIES}}": f"{summary['agencies']:,}",
        "{{CONTRACTORS}}": f"{summary['contractors']:,}",
        "{{MIN_DATE}}": summary["min_date"],
        "{{MAX_DATE}}": summary["max_date"],
    }
    for key, value in replacements.items():
        html = html.replace(key, str(value))

    leftovers = [key for key in replacements if key in html]
    if leftovers:
        raise RuntimeError(f"Unreplaced template placeholders: {leftovers}")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(html, encoding="utf-8")
    size_mb = OUTPUT_FILE.stat().st_size / 1e6
    print(f"Wrote {OUTPUT_FILE} ({size_mb:.2f} MB)")
    print(f"Embedded: {len(records):,} contract records, {len(metrics['models']['models'])} model results")


if __name__ == "__main__":
    main()
