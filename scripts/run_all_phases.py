#!/usr/bin/env python3
"""Windows-friendly sequential phase runner (0..8)."""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str]) -> int:
    print(f"+ {' '.join(cmd)}")
    p = subprocess.run(cmd, cwd=ROOT, text=True)
    return p.returncode


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--with-hidden-sim",
        action="store_true",
        help="Run full hidden-policy baseline gem5 matrix (long runtime).",
    )
    args = ap.parse_args()

    cmds = [
        ["python", "scripts/gen_env_manifest.py"],
        [
            "python",
            "gem5/run_benchmark_matrix_v2.py",
            "--no-sim",
            "--allow-missing-toolchain",
            "--modes",
            "xsc,base_ref,base_opt,det",
            "--range",
            "0",
            "23",
            "--csv",
            "gem5/results/benchmark_matrix_v2.csv",
        ],
        [
            "python",
            "scripts/validate_semantic_equivalence.py",
            "--csv",
            "gem5/results/benchmark_matrix_v2.csv",
            "--out",
            "results/baseline_semantic_checksums.csv",
        ],
        ["python", "scripts/phase2_hidden_policy.py"],
        ["python", "scripts/phase3_estimator_validation.py"],
        ["python", "scripts/phase4_target_cycles.py"],
        ["python", "scripts/phase5_dataset_task.py"],
        ["python", "scripts/phase6_hw_breakdown.py"],
        ["python", "scripts/phase7_claim_audit.py"],
        ["python", "scripts/phase8_package_artifact.py"],
    ]
    if args.with_hidden_sim:
        cmds.append(["python", "scripts/phase2_hidden_matrix.py"])
    for cmd in cmds:
        rc = run(cmd)
        if rc != 0:
            print(f"Phase command failed with rc={rc}: {' '.join(cmd)}")
            raise SystemExit(rc)
    # Host-compiler semantic equivalence in WSL (authoritative for ref vs opt codepaths).
    rc = run(
        [
            "wsl",
            "bash",
            "-lc",
            "cd /mnt/c/Users/omdag/OneDrive/Desktop/Xsc && "
            "python3 scripts/semantic_host_check.py --lo 0 --hi 23 "
            "--out results/baseline_semantic_host_check.csv",
        ]
    )
    if rc != 0:
        print("WARNING: semantic_host_check did not complete.")
    print("All phase commands executed.")


if __name__ == "__main__":
    main()
