#!/usr/bin/env python3
"""Convenience launcher for phase4 target-cycle study."""
from __future__ import annotations

import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    p = subprocess.run(["python", "scripts/phase4_target_cycles.py"], cwd=ROOT)
    raise SystemExit(p.returncode)


if __name__ == "__main__":
    main()
