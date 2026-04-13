#!/usr/bin/env python3
"""
HIL runner for Zynq ps_bridge: sends RUNALL over PS UART, records TEST_* lines.

  python fpga/run_hil_tests.py --port COM7

Outputs under fpga/results/ (override with --out-dir):
  raw_uart_log.txt, test_results.csv, test_results.json
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    import serial
except ImportError:
    print("Install pyserial: pip install pyserial", file=sys.stderr)
    sys.exit(2)

PAT = re.compile(r"^TEST_([1-5]):(PASS|FAIL):([0-9a-fA-F]+)\s*$")


def main() -> None:
    ap = argparse.ArgumentParser(description="XSC Zybo HIL (PS UART + RUNALL)")
    ap.add_argument("--port", required=True, help="Serial device (PS UART COM port)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--per-test-timeout", type=float, default=30.0)
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Directory for logs (default: fpga/results/<timestamp>/)",
    )
    args = ap.parse_args()

    script_dir = Path(__file__).resolve().parent
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = args.out_dir or (script_dir / "results" / ts)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_path = out_dir / "raw_uart_log.txt"
    csv_path = out_dir / "test_results.csv"
    json_path = out_dir / "test_results.json"

    ser = serial.Serial(args.port, args.baud, timeout=0.1)
    time.sleep(0.2)
    ser.reset_input_buffer()
    ser.write(b"RUNALL\r\n")
    ser.flush()

    results: dict[int, tuple[str, str]] = {}
    deadline = time.monotonic() + (5 * args.per_test_timeout) + 5.0
    buf = ""
    raw_lines: list[str] = []

    with raw_path.open("w", encoding="utf-8") as raw_f:
        while time.monotonic() < deadline and len(results) < 5:
            chunk = ser.read(256)
            if chunk:
                text = chunk.decode("utf-8", errors="replace")
                buf += text
                raw_f.write(text)
                raw_f.flush()
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                stripped = line.strip()
                if stripped:
                    raw_lines.append(stripped)
                m = PAT.match(stripped)
                if m:
                    n = int(m.group(1))
                    results[n] = (m.group(2), m.group(3))
            time.sleep(0.01)

    ser.close()

    rows = []
    ok = True
    for i in range(1, 6):
        if i not in results:
            rows.append({"test": i, "status": "TIMEOUT", "value_hex": ""})
            print(f"TEST_{i}:TIMEOUT (no line received)")
            ok = False
            continue
        pf, hx = results[i]
        val_int = int(hx, 16)
        rows.append({"test": i, "status": pf, "value_hex": hx.lower(), "value_uint": val_int})
        print(f"TEST_{i}:{pf}:0x{hx.lower()}")
        if pf != "PASS":
            ok = False

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["test", "status", "value_hex", "value_uint"])
        w.writeheader()
        for r in rows:
            w.writerow(
                {
                    "test": r["test"],
                    "status": r["status"],
                    "value_hex": r.get("value_hex", ""),
                    "value_uint": r.get("value_uint", ""),
                }
            )

    payload = {
        "timestamp_utc": ts,
        "port": args.port,
        "baud": args.baud,
        "overall_pass": ok,
        "tests": rows,
        "raw_line_count": len(raw_lines),
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"\nWrote {raw_path}\nWrote {csv_path}\nWrote {json_path}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
