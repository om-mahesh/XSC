#!/usr/bin/env python3
"""Compile/run SW baselines on host and compare semantic outputs."""
from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "gem5" / "benchmark_matrix_gem5.c"


def run_capture(cmd: list[str], cwd: Path) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def parse_out(text: str) -> str:
    m = re.search(r"bench_id=(\d+)\s+out=(\d+)", text)
    if not m:
        return ""
    return f"{m.group(1)}:{m.group(2)}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lo", type=int, default=0)
    ap.add_argument("--hi", type=int, default=23)
    ap.add_argument(
        "--out",
        type=Path,
        default=Path("results/baseline_semantic_host_check.csv"),
    )
    args = ap.parse_args()

    cc = shutil.which("gcc") or shutil.which("clang")
    if cc is None:
        raise SystemExit("No host C compiler found (gcc/clang).")

    rows = []
    build_dir = ROOT / "results" / "_semantic_host_build"
    build_dir.mkdir(parents=True, exist_ok=True)

    for bench_id in range(args.lo, args.hi + 1):
        ref_bin = build_dir / f"b{bench_id:02d}_ref.exe"
        opt_bin = build_dir / f"b{bench_id:02d}_opt.exe"

        c_ref = [cc, "-O2", "-DBASELINE", f"-DBENCH_ID={bench_id}", str(SRC), "-o", str(ref_bin)]
        c_opt = [cc, "-O3", "-DBASELINE_SWSC_OPT", f"-DBENCH_ID={bench_id}", str(SRC), "-o", str(opt_bin)]
        rc1, log1 = run_capture(c_ref, ROOT)
        rc2, log2 = run_capture(c_opt, ROOT)

        out_ref = ""
        out_opt = ""
        ok = 0
        if rc1 == 0 and rc2 == 0:
            r1, t1 = run_capture([str(ref_bin)], ROOT)
            r2, t2 = run_capture([str(opt_bin)], ROOT)
            out_ref = parse_out(t1)
            out_opt = parse_out(t2)
            ok = int(r1 == 0 and r2 == 0 and out_ref != "" and out_ref == out_opt)

        rows.append(
            {
                "id": bench_id,
                "ref_compile_rc": rc1,
                "opt_compile_rc": rc2,
                "ref_out": out_ref,
                "opt_out": out_opt,
                "match": ok,
                "ref_log_tail": log1[-300:] if rc1 != 0 else "",
                "opt_log_tail": log2[-300:] if rc2 != 0 else "",
            }
        )
        print(f"id={bench_id:02d} match={ok} ref={out_ref} opt={out_opt}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    ok = sum(int(r["match"]) for r in rows)
    print(f"Wrote {args.out} ({ok}/{len(rows)} matches)")
    if ok != len(rows):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
