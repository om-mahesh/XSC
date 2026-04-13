#!/usr/bin/env python3
"""Phase 5: dataset-backed task execution (UCI HAR if available, else digits fallback)."""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "task" / "phase5_status.json"


def run(cmd: list[str], cwd: Path | None = None) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=cwd or ROOT, capture_output=True, text=True)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    dl_rc, dl_log = (1, "download not attempted")
    pp_rc, pp_log = (1, "preprocess not attempted")
    inf_rc, inf_log = (1, "inference not attempted")
    task_used = "digits"

    dl_rc, dl_log = run(["python", "benchmarks/datasets/uci_har/download.py"])
    if dl_rc == 0:
        pp_rc, pp_log = run(["python", "benchmarks/uci_har/preprocess.py"])
        if pp_rc == 0:
            inf_rc, inf_log = run(
                [
                    "python",
                    "evaluation/run_task_inference.py",
                    "--task",
                    "uci_har",
                    "--bits",
                    "32",
                    "64",
                    "128",
                    "--max-test",
                    "300",
                    "--policies",
                    "deterministic,fixed,hidden,xsc,sobol",
                    "--out",
                    "results/task/uci_har_metrics.csv",
                ]
            )
            task_used = "uci_har"

    if inf_rc != 0:
        inf_rc, inf_log = run(
            [
                "python",
                "evaluation/run_task_inference.py",
                "--task",
                "digits",
                "--bits",
                "32",
                "64",
                "128",
                "--max-test",
                "300",
                "--policies",
                "deterministic,fixed,hidden,xsc,sobol",
                "--out",
                "results/task/digits_metrics.csv",
            ]
        )
        task_used = "digits"

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "phase": 5,
        "status": "PASS" if inf_rc == 0 else "PARTIAL_OR_BLOCKED",
        "task_used": task_used,
        "download_returncode": dl_rc,
        "preprocess_returncode": pp_rc,
        "inference_returncode": inf_rc,
        "download_log_tail": dl_log[-2500:],
        "preprocess_log_tail": pp_log[-2500:],
        "inference_log_tail": inf_log[-2500:],
        "outputs": [
            "results/task/uci_har_metrics.csv",
            "results/task/digits_metrics.csv",
        ],
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
