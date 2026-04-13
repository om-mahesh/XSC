#!/usr/bin/env python3
"""Synthesize SCC monitor across precision settings (Q1.f)."""
from __future__ import annotations

import csv
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
LIB = "/home/om/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
OUT = ROOT / "results" / "estimator_precision_synth.csv"
GE_UM2 = 4.14


def run_yosys(frac_bits: int) -> tuple[float | None, str]:
    tcl = ROOT / "results" / f"tmp_precision_{frac_bits}.tcl"
    tcl.write_text(
        "\n".join(
            [
                "read_verilog -sv rtl/include/xsc_pkg.sv",
                "read_verilog -sv rtl/scc_monitor.sv",
                f"chparam -set SCC_FRAC_BITS {frac_bits} scc_monitor",
                "hierarchy -top scc_monitor -check",
                "synth -top scc_monitor -flatten",
                f"dfflibmap -liberty {LIB}",
                f"abc -liberty {LIB} -fast",
                f"stat -liberty {LIB}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    cmd = ["wsl", "bash", "-lc", f"cd /mnt/c/Users/omdag/OneDrive/Desktop/Xsc && yosys -s /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/results/tmp_precision_{frac_bits}.tcl"]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    out = (p.stdout or "") + "\n" + (p.stderr or "")
    if p.returncode != 0:
        return None, out[-4000:]
    m = re.search(r"Chip area for module '\\scc_monitor':\s*([0-9.]+)", out)
    if not m:
        return None, out[-4000:]
    return float(m.group(1)), out[-4000:]


def main() -> None:
    rows = []
    for frac_bits in (14, 12, 10, 8, 6):
        area, tail = run_yosys(frac_bits)
        rows.append(
            {
                "format": f"Q1.{frac_bits}",
                "frac_bits": frac_bits,
                "area_um2": "" if area is None else f"{area:.2f}",
                "ge_est": "" if area is None else f"{area / GE_UM2:.1f}",
                "status": "PASS" if area is not None else "FAIL",
                "log_tail": tail.replace("\n", "\\n")[:1200],
            }
        )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
