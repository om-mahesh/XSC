#!/usr/bin/env python3
"""Phase 3b: estimator precision / threshold-agreement ablation."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent.parent
OUT_CSV = ROOT / "results" / "estimator_precision_ablation.csv"
OUT_JSON = ROOT / "results" / "estimator_precision_ablation.json"


def quantize_signed(v: int, frac_bits: int) -> int:
    """Quantize Q1.14 signed value to Q1.frac_bits and back to Q1.14 domain."""
    shift = 14 - frac_bits
    if shift <= 0:
        return int(v)
    q = int(round(v / float(1 << shift))) * (1 << shift)
    return max(-32768, min(32767, q))


def main() -> None:
    rng = np.random.default_rng(2026)
    n_samples = 20000
    threshold_q14 = 1638  # |SCC| > 0.1 in Q1.14

    # Generate synthetic full-range SCC estimates in Q1.14 domain.
    # Mixture biases around threshold and tails, to stress decision boundary.
    base = np.concatenate(
        [
            rng.normal(0.0, 0.08, n_samples // 2),
            rng.normal(0.0, 0.22, n_samples // 2),
        ]
    )
    base = np.clip(base, -1.0, 1.0)
    full_q14 = np.round(base * 16384.0).astype(np.int32)
    full_q14 = np.clip(full_q14, -32768, 32767)

    ref_high = np.abs(full_q14) > threshold_q14

    rows: list[dict[str, object]] = []
    for frac_bits in (14, 12, 10, 8, 6):
        qv = np.array([quantize_signed(int(v), frac_bits) for v in full_q14], dtype=np.int32)
        err = np.abs(qv - full_q14) / 16384.0
        high = np.abs(qv) > threshold_q14

        tp = int(np.sum(high & ref_high))
        tn = int(np.sum((~high) & (~ref_high)))
        fp = int(np.sum(high & (~ref_high)))
        fn = int(np.sum((~high) & ref_high))
        rows.append(
            {
                "format": f"Q1.{frac_bits}",
                "samples": n_samples,
                "mae_vs_q1_14": float(np.mean(err)),
                "max_abs_err_vs_q1_14": float(np.max(err)),
                "threshold_agreement": float((tp + tn) / n_samples),
                "false_positive_rate": float(fp / n_samples),
                "false_negative_rate": float(fn / n_samples),
                "tp": tp,
                "tn": tn,
                "fp": fp,
                "fn": fn,
            }
        )

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # Pick compact summary for paper macros.
    row_q10 = next(r for r in rows if r["format"] == "Q1.10")
    row_q8 = next(r for r in rows if r["format"] == "Q1.8")
    OUT_JSON.write_text(
        json.dumps(
            {
                "samples": n_samples,
                "threshold_q14": threshold_q14,
                "q10_threshold_agreement": row_q10["threshold_agreement"],
                "q8_threshold_agreement": row_q8["threshold_agreement"],
                "q10_mae_vs_q1_14": row_q10["mae_vs_q1_14"],
                "q8_mae_vs_q1_14": row_q8["mae_vs_q1_14"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {OUT_CSV}")
    print(f"Wrote {OUT_JSON}")


if __name__ == "__main__":
    main()
