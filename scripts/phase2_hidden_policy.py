#!/usr/bin/env python3
"""Phase 2: hidden-policy baseline implementation and smoke test."""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "phase2_hidden_policy_status.json"


def run_cmd(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    out = (p.stdout or "") + (p.stderr or "")
    return p.returncode, out[-4000:]


def run_wsl(cmd: str) -> tuple[int, str]:
    p = subprocess.run(["wsl", "bash", "-lc", cmd], cwd=ROOT, capture_output=True, text=True)
    out = (p.stdout or "") + (p.stderr or "")
    return p.returncode, out[-4000:]


def main() -> None:
    candidates = [ROOT / "rtl" / "xsc_top_hidden.sv", ROOT / "rtl" / "xsc_top.sv"]
    hidden_matrix_done = (ROOT / "gem5" / "results" / "benchmark_matrix_v2_hidden_full.csv").exists()
    smoke_rc = -1
    smoke_log = "not_run"
    smoke_vvp = ROOT / "verification" / "sim_hidden.vvp"

    ran_local = False
    ran_wsl = False
    if shutil.which("iverilog") and shutil.which("vvp"):
        ran_local = True
        compile_cmd = [
            "iverilog",
            "-g2012",
            "-s",
            "tb_hidden_policy_smoke",
            "-o",
            str(smoke_vvp),
            str(ROOT / "rtl" / "include" / "xsc_pkg.sv"),
            str(ROOT / "rtl" / "sng_unit.sv"),
            str(ROOT / "rtl" / "scc_monitor.sv"),
            str(ROOT / "rtl" / "scdot_unit.sv"),
            str(ROOT / "rtl" / "scwt_reg.sv"),
            str(ROOT / "rtl" / "xsc_top.sv"),
            str(ROOT / "rtl" / "xsc_top_hidden.sv"),
            str(ROOT / "verification" / "tb_hidden_policy_smoke.v"),
        ]
        c_rc, c_log = run_cmd(compile_cmd)
        if c_rc == 0:
            smoke_rc, smoke_log = run_cmd(["vvp", str(smoke_vvp)])
        else:
            smoke_rc = c_rc
            smoke_log = c_log

    elif shutil.which("wsl"):
        ran_wsl = True
        cmd = (
            "cd /mnt/c/Users/omdag/OneDrive/Desktop/Xsc && "
            "iverilog -g2012 -s tb_hidden_policy_smoke -o verification/sim_hidden.vvp "
            "rtl/include/xsc_pkg.sv rtl/sng_unit.sv rtl/scc_monitor.sv rtl/scdot_unit.sv "
            "rtl/scwt_reg.sv rtl/xsc_top.sv rtl/xsc_top_hidden.sv verification/tb_hidden_policy_smoke.v "
            "&& timeout 60s vvp verification/sim_hidden.vvp"
        )
        smoke_rc, smoke_log = run_wsl(cmd)

    status = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "phase": 2,
        "hidden_policy_rtl_present": (ROOT / "rtl" / "xsc_top_hidden.sv").exists(),
        "checked_files": [str(p.relative_to(ROOT)) for p in candidates if p.exists()],
        "smoke_test": {
            "ran": ran_local or ran_wsl,
            "runner": "local" if ran_local else ("wsl" if ran_wsl else "none"),
            "returncode": smoke_rc,
            "log_tail": smoke_log,
        },
        "next_required_actions": ["Integrate hidden-policy mode in gem5 benchmark model"],
        "hidden_baseline_matrix": {
            "present": hidden_matrix_done,
            "path": "gem5/results/benchmark_matrix_v2_hidden_full.csv" if hidden_matrix_done else "",
        },
        "status": "PASS" if smoke_rc == 0 else ("PARTIAL_OR_BLOCKED" if smoke_rc != 124 else "SIM_TIMEOUT"),
    }
    if hidden_matrix_done:
        status["next_required_actions"] = []
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(status, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")
    if smoke_rc == 0:
        print("Phase 2 hidden-policy smoke test passed.")
    else:
        print("Phase 2 hidden-policy implemented; smoke test pending or failed.")


if __name__ == "__main__":
    main()
