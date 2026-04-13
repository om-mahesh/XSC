#!/usr/bin/env python3
"""
Closed-loop SCC control experiment (16-tap unipolar FIR, RTL-accurate SCC monitor).

Compared policies:
  fixed         — Both SCGEN streams use perm 0 for all bits (matches rmse_sweep mode A).
                  No SCRD in the inner loop.
  instrumented — Same as fixed, but one SCRD read per bit (value discarded). Isolates
                  ``observation without actuation''.
  static_split  — Fixed per-tap permutation fan-out (perm_c=(2·tap) mod 8, perm_x=(2·tap+1) mod 8),
                  matching the default gem5 FIR ( Listing: fir16_gem5.c). No runtime SCC use.
  blind_chunk   — Open-loop: rotate both perms after every 32-bit \emph{chunk} without ever
                  reading SCC (honors one SCRD per 32-bit SCDOT burst cadence, but actuation
                  is time-driven, not correlation-driven).
  closed        — SCRD after each bit; bump perms on |SCC|>θ (rmse_sweep mode~B). Models a
                  firmware loop that samples SCC aggressively; same estimator as RTL.

Instruction counts: SCRD polls = N per tap for instrumented, closed, and closed_init_static;
0 for fixed and static_split. Perm bumps count SCC-threshold actuations for closed policies.
Optional policy blind_chunk (32-bit time-based rotation without SCC-guided bumps) remains for ablations.

Outputs evaluation/out/eval_closed_loop_fir.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
if str(_SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT.parent))

import numpy as np

from xsc_rtl_model import LFSR16, SCCMonitorFullRange, THRESHOLD_Q1_14_DEFAULT, scgen_word, popcount_u32

COEFFS = np.array([8, 16, 32, 64, 96, 128, 160, 192, 192, 160, 128, 96, 64, 32, 16, 8], dtype=np.float64)
INPUTS = np.array(
    [100, 150, 200, 180, 160, 140, 120, 100, 80, 60, 40, 60, 80, 100, 120, 140],
    dtype=np.float64,
)
C_U = COEFFS / 255.0
X_U = INPUTS / 255.0
EXACT_DOT = float(np.dot(C_U, X_U))


def _seed_taps(trial_seed: int, tap_i: int) -> tuple[int, int]:
    seed_c = (trial_seed * 1315423911 + tap_i * 2654435761 + int(C_U[tap_i] * 255)) & 0xFFFF or 1
    seed_x = (trial_seed * 2246822519 + tap_i * 3266489917 + int(X_U[tap_i] * 255)) & 0xFFFF or 1
    return seed_c, seed_x


def run_one_tap(
    n_bits: int,
    trial_seed: int,
    tap_i: int,
    policy: str,
    threshold: int = THRESHOLD_Q1_14_DEFAULT,
) -> tuple[float, int, int]:
    """Returns (estimate, scrd_polls, perm_bumps)."""
    seed_c, seed_x = _seed_taps(trial_seed, tap_i)
    lc = LFSR16(seed_c)
    lx = LFSR16(seed_x)
    mon = SCCMonitorFullRange(threshold=threshold)
    pop = 0
    polls = 0
    bumps = 0

    if policy in ("fixed", "instrumented"):
        perm_c = 0
        perm_x = 0
    elif policy == "static_split":
        perm_c = (2 * tap_i) & 7
        perm_x = (2 * tap_i + 1) & 7
    elif policy == "closed":
        perm_c = 0
        perm_x = tap_i % 8
    elif policy == "closed_init_static":
        perm_c = (2 * tap_i) & 7
        perm_x = (2 * tap_i + 1) & 7
    elif policy == "blind_chunk":
        perm_c = 0
        perm_x = tap_i % 8
    else:
        raise ValueError(policy)

    if policy == "blind_chunk":
        bits_done = 0
        while bits_done < n_bits:
            chunk = min(32, n_bits - bits_done)
            if chunk == 32:
                sw = scgen_word(lc, perm_c)
                sx = scgen_word(lx, perm_x)
            else:
                sw = 0
                sx = 0
                for k in range(chunk):
                    sw |= lc.permuted_bit(perm_c) << k
                    sx |= lx.permuted_bit(perm_x) << k
                    lc.step()
                    lx.step()
            mask = (1 << chunk) - 1
            pop += popcount_u32((sw & sx) & mask)
            for k in range(chunk):
                ba = (sw >> k) & 1
                bb = (sx >> k) & 1
                mon.step(ba, bb, True)
            polls += 1
            perm_c = (perm_c + 1) & 7
            perm_x = (perm_x + 1) & 7
            bumps += 1
            bits_done += chunk
        return pop / float(n_bits), polls, bumps

    for bit_i in range(n_bits):
        bc = lc.permuted_bit(perm_c)
        bx = lx.permuted_bit(perm_x)
        pop += bc * bx
        lc.step()
        lx.step()

        _, hc = mon.step(bc, bx, True)

        if policy == "instrumented":
            polls += 1
            _ = mon.scc_reg
        elif policy in ("closed", "closed_init_static"):
            polls += 1
            if hc:
                perm_c = (perm_c + 1) & 7
                perm_x = (perm_x + 1) & 7
                bumps += 1

    return pop / float(n_bits), polls, bumps


def run_fir_trial(n_bits: int, trial_seed: int, policy: str) -> tuple[float, float, float]:
    acc = 0.0
    polls = 0
    bumps = 0
    for tap_i in range(16):
        est, p, b = run_one_tap(n_bits, trial_seed, tap_i, policy)
        acc += est
        polls += p
        bumps += b
    return acc, polls / 16.0, bumps / 16.0


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trials", type=int, default=2000)
    ap.add_argument("--base-seed", type=int, default=42)
    args = ap.parse_args()

    rng = np.random.default_rng(args.base_seed)
    n_list = [128, 256]
    # Default publish list: omit blind_chunk unless exploring time-based open-loop rotation.
    policies = ["fixed", "instrumented", "static_split", "closed", "closed_init_static"]

    out: dict = {
        "kernel": "16_tap_FIR_unipolar",
        "exact_dot": EXACT_DOT,
        "trials": args.trials,
        "threshold_q14": int(THRESHOLD_Q1_14_DEFAULT),
        "results": {},
    }

    for n in n_list:
        out["results"][str(n)] = {}
        for pol in policies:
            errs = []
            poll_acc = 0.0
            bump_acc = 0.0
            for _ in range(args.trials):
                ts = int(rng.integers(0, 2**31 - 1))
                acc, apo, abu = run_fir_trial(n, ts, pol)
                errs.append(acc - EXACT_DOT)
                poll_acc += apo
                bump_acc += abu
            rmse = float(np.sqrt(np.mean(np.square(np.array(errs, dtype=np.float64)))))
            out["results"][str(n)][pol] = {
                "rmse": rmse,
                "mean_scrd_polls_per_tap": float(poll_acc / args.trials),
                "mean_corr_actuated_perm_bumps_per_tap": float(bump_acc / args.trials),
            }
            print(
                f"N={n} policy={pol:13s} RMSE={rmse:.6f}  polls/tap={poll_acc/args.trials:.2f}  actuated_bumps/tap={bump_acc/args.trials:.3f}",
                flush=True,
            )

    outp = _SCRIPT.parent / "out" / "eval_closed_loop_fir.json"
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Wrote {outp}", flush=True)


if __name__ == "__main__":
    main()
