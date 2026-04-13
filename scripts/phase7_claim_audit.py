#!/usr/bin/env python3
"""Phase 7: basic claim-audit extractor from manuscript."""
from __future__ import annotations

import csv
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "paper" / "main.tex"
OUT = ROOT / "results" / "claim_trace.csv"

PATTERNS = [
    ("speedup_claim", re.compile(r"\b\d+(\.\d+)?\\times\b")),
    ("energy_claim", re.compile(r"\bEDP\b|\benergy\b", re.IGNORECASE)),
    ("accuracy_claim", re.compile(r"\bRMSE\b|\bMAE\b|\bagreement\b", re.IGNORECASE)),
    ("target_scope", re.compile(r"gem5|PicoRV32|RV64|RV32", re.IGNORECASE)),
]


def main() -> None:
    text = TEX.read_text(encoding="utf-8", errors="ignore")
    rows = []
    lines = text.splitlines()
    for idx, line in enumerate(lines, start=1):
        for kind, pat in PATTERNS:
            if pat.search(line):
                rows.append({"line": idx, "claim_type": kind, "text": line.strip()[:300]})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["line", "claim_type", "text"])
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {OUT} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
