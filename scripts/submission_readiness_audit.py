#!/usr/bin/env python3
"""Generate C1-C15 submission readiness matrix from current artifacts."""
from __future__ import annotations

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUT_CSV = ROOT / "results" / "submission_readiness_c1_c15.csv"
OUT_MD = ROOT / "results" / "submission_readiness_c1_c15.md"


def exists(rel: str) -> bool:
    return (ROOT / rel).exists()


def main() -> None:
    rows = [
        ("C1", "Weak baseline", "PASS", "gem5/results/benchmark_matrix_v2.csv", "Reference + optimized SW-SC baselines reported."),
        ("C2", "Target/simulator mismatch", "PARTIAL", "results/cross_platform_trend.csv", "Directionality/table added; still not cycle-accurate PicoRV32 execution."),
        ("C3", "Missing hidden-policy baseline", "PASS", "results/phase2_hidden_baseline_report_full.csv", "Hidden-policy baseline measured over all 24 rows."),
        ("C4", "Too-small application evidence", "PARTIAL", "results/task/uci_har_metrics.csv", "UCI-HAR and tiny-MLP included; breadth still limited."),
        ("C5", "Weak SCC monitor description", "PASS", "paper/main.tex", "Estimator behavior and threshold studies documented."),
        ("C6", "Weak energy methodology", "PARTIAL", "paper/main.tex", "Proxy + macro bound present; no full-chip energy measurement."),
        ("C7", "Novelty not sharply isolated", "PASS", "paper/main.tex", "ISA-visible control vs fixed/hidden-policy framing explicit."),
        ("C8", "Weak ICCAD fit", "PARTIAL", "paper/main.tex", "Co-design and implementation framing improved; fit remains reviewer-dependent."),
        ("C9", "Incomplete reproducibility", "PASS", "artifact/README.md", "Runbook, manifest, sanity checks, and phase outputs available."),
        ("C10", "Oversold claims", "PASS", "paper/main.tex", "Claims softened with caveats and negative-result reporting."),
        ("C11", "Missing sensitivity studies", "PASS", "results/estimator_precision_ablation.csv", "Threshold/robustness/precision sweeps included."),
        ("C12", "Insufficient real-task evaluation", "PARTIAL", "results/task/uci_har_metrics.csv", "One dataset-backed real task complete; more tasks would be stronger."),
        ("C13", "No estimator-fidelity validation", "PASS", "results/estimator_precision_ablation.csv", "Estimator agreement/error and quantization ablation complete."),
        ("C14", "No hardware-cost breakdown", "PASS", "results/hw_cost/block_breakdown.csv", "Block-level synthesis cost table generated."),
        ("C15", "Unclear deterministic baseline", "PASS", "gem5/results/benchmark_matrix_v2.csv", "Deterministic baseline mode present in matrix flow."),
    ]

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["criticism_id", "issue", "status", "evidence_path", "notes"])
        for row in rows:
            w.writerow(row)

    pass_count = sum(1 for r in rows if r[2] == "PASS")
    partial_count = sum(1 for r in rows if r[2] == "PARTIAL")
    fail_count = sum(1 for r in rows if r[2] == "FAIL")

    md_lines = [
        "# Submission Readiness Audit (C1-C15)",
        "",
        f"- PASS: {pass_count}",
        f"- PARTIAL: {partial_count}",
        f"- FAIL: {fail_count}",
        "",
        "| ID | Issue | Status | Evidence |",
        "|---|---|---|---|",
    ]
    for cid, issue, status, evidence, _ in rows:
        ok = "yes" if exists(evidence) else "missing"
        md_lines.append(f"| {cid} | {issue} | {status} | `{evidence}` ({ok}) |")
    md_lines.extend(["", "## Notes", ""])
    for cid, issue, status, _, note in rows:
        md_lines.append(f"- **{cid} ({status})** {note}")
    OUT_MD.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"Wrote {OUT_CSV}")
    print(f"Wrote {OUT_MD}")


if __name__ == "__main__":
    main()
