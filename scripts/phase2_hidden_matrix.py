#!/usr/bin/env python3
"""Phase 2b: run/merge hidden-policy baseline gem5 matrix and summarize."""
from __future__ import annotations

import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str]) -> int:
    print(f"+ {' '.join(cmd)}")
    p = subprocess.run(cmd, cwd=ROOT, text=True)
    return p.returncode


def main() -> None:
    cmds = [
        [
            "wsl",
            "bash",
            "-lc",
            "cd /mnt/c/Users/omdag/OneDrive/Desktop/Xsc && "
            "python3 -u gem5/run_benchmark_matrix_v2.py "
            "--modes xsc,base_hidden --range 0 16 --gcc riscv64-linux-gnu-gcc "
            "--csv gem5/results/benchmark_matrix_v2_hidden_00_16.csv",
        ],
        [
            "wsl",
            "bash",
            "-lc",
            "cd /mnt/c/Users/omdag/OneDrive/Desktop/Xsc && "
            "python3 -u gem5/run_benchmark_matrix_v2.py "
            "--modes xsc,base_hidden --range 17 23 --gcc riscv64-linux-gnu-gcc "
            "--csv gem5/results/benchmark_matrix_v2_hidden_ai.csv",
        ],
        [
            "python",
            "-c",
            (
                "import csv;from pathlib import Path;"
                "root=Path('gem5/results');"
                "files=[root/'benchmark_matrix_v2_hidden_00_16.csv',root/'benchmark_matrix_v2_hidden_ai.csv'];"
                "rows={};"
                "import builtins;"
                "[(rows.__setitem__(int(r['id']),r)) for p in files for r in csv.DictReader(p.open())];"
                "out=root/'benchmark_matrix_v2_hidden_full.csv';"
                "keys=sorted({k for r in rows.values() for k in r.keys()});"
                "f=out.open('w',newline='',encoding='utf-8');"
                "w=csv.DictWriter(f,fieldnames=keys);w.writeheader();"
                "[w.writerow(rows[i]) for i in sorted(rows)];"
                "f.close();"
                "print(f'Wrote {out} rows={len(rows)}')"
            ),
        ],
        [
            "python",
            "scripts/phase2_hidden_baseline_report.py",
            "--in-csv",
            "gem5/results/benchmark_matrix_v2_hidden_full.csv",
            "--out-csv",
            "results/phase2_hidden_baseline_report_full.csv",
            "--out-tex",
            "paper/phase2_hidden_metrics.tex",
        ],
    ]
    for cmd in cmds:
        rc = run(cmd)
        if rc != 0:
            raise SystemExit(rc)


if __name__ == "__main__":
    main()
