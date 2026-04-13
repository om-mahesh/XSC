#!/usr/bin/env python3
"""Phase 6: hardware-cost breakdown via host Yosys synthesis."""
from __future__ import annotations

import csv
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "hw_cost" / "block_breakdown.csv"
LIB = "/home/om/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
GE_UM2 = 4.14


def run_stat(top: str, files: list[str], params: dict[str, int] | None = None) -> tuple[float | None, str]:
    tag = re.sub(r"[^a-zA-Z0-9_]", "_", top)
    tcl = ROOT / "results" / f"tmp_hw_{tag}.tcl"
    lines = [f"read_verilog -sv {f}" for f in files]
    if params:
        for k, v in params.items():
            lines.append(f"chparam -set {k} {v} {top}")
    lines.extend(
        [
            f"hierarchy -top {top} -check",
            f"synth -top {top} -flatten",
            f"dfflibmap -liberty {LIB}",
            f"abc -liberty {LIB} -fast",
            f"stat -liberty {LIB}",
            "",
        ]
    )
    tcl.write_text("\n".join(lines), encoding="utf-8")
    cmd = ["wsl", "bash", "-lc", f"cd /mnt/c/Users/omdag/OneDrive/Desktop/Xsc && yosys -s /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/results/tmp_hw_{tag}.tcl"]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    out = (p.stdout or "") + "\n" + (p.stderr or "")
    if p.returncode != 0:
        return None, out[-1600:]
    m = re.search(rf"Chip area for module '\\{top}':\s*([0-9.]+)", out)
    if not m:
        return None, out[-1600:]
    return float(m.group(1)), out[-1600:]


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    jobs = [
        ("sng_unit", "sng_unit", ["rtl/include/xsc_pkg.sv", "rtl/sng_unit.sv"], None),
        ("scc_monitor_q14", "scc_monitor", ["rtl/include/xsc_pkg.sv", "rtl/scc_monitor.sv"], {"SCC_FRAC_BITS": 14}),
        ("scc_monitor_q10", "scc_monitor", ["rtl/include/xsc_pkg.sv", "rtl/scc_monitor.sv"], {"SCC_FRAC_BITS": 10}),
        ("scdot_unit", "scdot_unit", ["rtl/scdot_unit.sv"], None),
        ("scwt_reg", "scwt_reg", ["rtl/scwt_reg.sv"], None),
        (
            "xsc_top",
            "xsc_top",
            ["rtl/include/xsc_pkg.sv", "rtl/sng_unit.sv", "rtl/scc_monitor.sv", "rtl/scdot_unit.sv", "rtl/scwt_reg.sv", "rtl/xsc_top.sv"],
            {"HIDDEN_POLICY": 0},
        ),
        (
            "xsc_top_hidden",
            "xsc_top",
            ["rtl/include/xsc_pkg.sv", "rtl/sng_unit.sv", "rtl/scc_monitor.sv", "rtl/scdot_unit.sv", "rtl/scwt_reg.sv", "rtl/xsc_top.sv"],
            {"HIDDEN_POLICY": 1},
        ),
        ("picorv32_core", "picorv32", ["rtl/picorv32.v"], None),
    ]
    for label, top, files, params in jobs:
        area, tail = run_stat(top, files, params)
        rows.append(
            {
                "block": label,
                "top": top,
                "area_um2": "" if area is None else f"{area:.2f}",
                "ge_est": "" if area is None else f"{area / GE_UM2:.1f}",
                "status": "PASS" if area is not None else "FAIL",
                "log_tail": tail.replace("\n", "\\n")[:1000],
            }
        )
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["block", "top", "area_um2", "ge_est", "status", "log_tail"])
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
