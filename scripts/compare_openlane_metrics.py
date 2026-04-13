#!/usr/bin/env python3
"""Print a Markdown table comparing OpenLane `final/metrics.json` files."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

# (metrics key or prefix, column header)
ROWSPEC: list[tuple[str, str]] = [
    ("label", "Run"),
    ("design__die__area", "die_um2"),
    ("design__core__area", "core_um2"),
    ("design__instance__utilization", "inst_util (0–1)"),
    ("design__instance__area", "stdcell_um2"),
    ("route__wirelength", "WL_um"),
    ("route__drc_errors", "rt_DRC"),
    ("timing__setup__ws__corner:nom_tt_025C_1v80", "setup_WS_ns_TT"),
    ("timing__setup__wns__corner:nom_tt_025C_1v80", "setup_WNS_ns_TT"),
    ("magic__drc_error__count", "magic_DRC"),
    ("design__lvs_error__count", "LVS_err"),
    ("design__instance__count", "instances"),
]


def pick(m: dict, k: str):
    if k in m:
        return m[k]
    for kk, vv in m.items():
        if "-" not in k and kk.startswith(k + "__"):
            return vv
        if kk.startswith(k):
            return vv
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("metrics_json", nargs="+", type=Path)
    ap.add_argument("--label", nargs="*", help="One label per metrics file (default: parent dir name)")
    args = ap.parse_args()

    labels = list(args.label) if args.label else []
    table_rows: list[dict] = []
    for i, p in enumerate(args.metrics_json):
        lab = labels[i] if i < len(labels) else p.parent.parent.name
        m = json.loads(p.read_text(encoding="utf-8"))
        row: dict = {"label": lab}
        for key, _hdr in ROWSPEC[1:]:
            row[key] = pick(m, key)
        table_rows.append(row)

    headers = [h for _k, h in ROWSPEC]
    print("| " + " | ".join(headers) + " |")
    print("|" + "|".join(["---"] * len(headers)) + "|")
    for row in table_rows:
        cells = [row["label"]] + [
            str(row.get(k, "")) for k, _h in ROWSPEC if k != "label"
        ]
        print("| " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
