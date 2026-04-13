#!/usr/bin/env python3
"""Phase 3: run estimator and correlation validation scripts."""
from __future__ import annotations

import subprocess
from pathlib import Path
import os


ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str], cwd: Path) -> None:
    print(f"+ {' '.join(cmd)}")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run(cmd, cwd=cwd, text=True, env=env)
    if p.returncode != 0:
        raise SystemExit(p.returncode)


def main() -> None:
    run(["python", "verification/corr_robustness_sweep.py"], ROOT)
    run(["python", "evaluation/estimator_accuracy.py"], ROOT)
    run(["python", "scripts/phase3_precision_ablation.py"], ROOT)
    run(["python", "scripts/phase3_precision_synth.py"], ROOT)
    print("Phase 3 complete: generated estimator/correlation artifacts.")


if __name__ == "__main__":
    main()
