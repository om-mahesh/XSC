#!/usr/bin/env python3
"""Phase 8: final artifact packaging sanity checks."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "artifact" / "final_sanity.json"


def exists_rel(p: str) -> dict[str, object]:
    q = ROOT / p
    return {"path": p, "exists": q.exists(), "size": q.stat().st_size if q.exists() else 0}


def main() -> None:
    checks = [
        exists_rel("artifact/env_manifest.json"),
        exists_rel("gem5/results/benchmark_matrix_v2.csv"),
        exists_rel("results/baseline_semantic_checksums.csv"),
        exists_rel("results/claim_trace.csv"),
        exists_rel("results/hw_cost/block_breakdown.csv"),
    ]
    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
        "all_pass": all(bool(c["exists"]) for c in checks),
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")
    if not payload["all_pass"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
