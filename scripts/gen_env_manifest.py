#!/usr/bin/env python3
"""Phase 0: collect host/tool environment manifest."""
from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "artifact" / "env_manifest.json"


def run_capture(cmd: list[str]) -> dict[str, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        return {
            "cmd": " ".join(cmd),
            "returncode": str(p.returncode),
            "stdout": (p.stdout or "").strip()[:2000],
            "stderr": (p.stderr or "").strip()[:2000],
        }
    except Exception as exc:  # pragma: no cover
        return {"cmd": " ".join(cmd), "error": str(exc)}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)

    tool_cmds = {
        "python3": ["python3", "--version"],
        "gcc_rv64": ["riscv64-linux-gnu-gcc", "--version"],
        "iverilog": ["iverilog", "-V"],
        "verilator": ["verilator", "--version"],
        "yosys": ["yosys", "-V"],
        "openroad": ["openroad", "-version"],
        "git": ["git", "--version"],
    }

    tools: dict[str, dict[str, str]] = {}
    for name, cmd in tool_cmds.items():
        if shutil.which(cmd[0]) is None:
            tools[name] = {"cmd": " ".join(cmd), "missing": "true"}
            continue
        tools[name] = run_capture(cmd)

    important_paths = [
        ROOT / "paper" / "main.tex",
        ROOT / "gem5" / "benchmark_matrix_gem5.c",
        ROOT / "gem5" / "run_benchmark_matrix.py",
        ROOT / "rtl" / "xsc_pcpi_wrapper.v",
        ROOT / "rtl" / "scc_monitor.sv",
    ]

    files = {}
    for p in important_paths:
        if p.exists():
            files[str(p.relative_to(ROOT))] = {
                "sha256": sha256_file(p),
                "size_bytes": p.stat().st_size,
            }

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "host": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "machine": platform.machine(),
        },
        "workspace_root": str(ROOT),
        "tools": tools,
        "important_files": files,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
