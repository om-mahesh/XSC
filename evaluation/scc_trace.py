#!/usr/bin/env python3
"""EVALUATION 2 — SCC trace for CNN-MAC (72 SCDOT): adversarial vs XSC-managed."""
from __future__ import annotations

import json
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
if str(_SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT.parent))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from xsc_rtl_model import LFSR16, SCCMonitorFullRange, THRESHOLD_Q1_14_DEFAULT, scgen_word

KH, KW, CH = 3, 3, 8
# Paper-style trace: one 32b SCDOT per (kh,kw,ch) => 72 steps (not 576 multi-chunk MAC).
CHUNKS = 1
WEIGHTS = np.array(
    [
        [[32, 64, 16, 48, 80, 112, 144, 176], [48, 96, 32, 64, 96, 128, 160, 192], [32, 64, 16, 48, 80, 112, 144, 176]],
        [[64, 128, 48, 96, 128, 160, 192, 224], [128, 192, 96, 160, 192, 224, 240, 248], [64, 128, 48, 96, 128, 160, 192, 224]],
        [[32, 64, 16, 48, 80, 112, 144, 176], [48, 96, 32, 64, 96, 128, 160, 192], [32, 64, 16, 48, 80, 112, 144, 176]],
    ],
    dtype=np.uint8,
)
INPUTS = np.array(
    [
        [[100, 150, 120, 200, 80, 160, 140, 100], [120, 180, 140, 220, 100, 180, 160, 120], [110, 160, 130, 210, 90, 170, 150, 110]],
        [[130, 190, 150, 230, 110, 190, 170, 130], [200, 240, 180, 250, 150, 220, 200, 180], [140, 200, 160, 240, 120, 200, 180, 140]],
        [[90, 140, 110, 190, 70, 150, 130, 90], [100, 150, 120, 200, 80, 160, 140, 100], [95, 145, 115, 195, 75, 155, 135, 95]],
    ],
    dtype=np.uint8,
)


def _signed16(x: int) -> float:
    x &= 0xFFFF
    if x >= 0x8000:
        x -= 0x10000
    return float(x)


def run_cnn_trace(adversarial: bool, threshold: int = THRESHOLD_Q1_14_DEFAULT):
    scc = SCCMonitorFullRange(threshold=threshold)
    perm_c = 0
    bump_next = False
    trace: list[float] = []
    high_corr_steps: list[int] = []
    perm_switch_steps: list[int] = []
    step = 0

    for kh in range(KH):
        for kw in range(KW):
            for ch in range(CH):
                w = int(WEIGHTS[kh, kw, ch])
                x = int(INPUTS[kh, kw, ch])
                for c in range(CHUNKS):
                    step += 1
                    if not adversarial and bump_next:
                        perm_c = (perm_c + 1) & 7
                        perm_switch_steps.append(step)
                        bump_next = False

                    if adversarial:
                        pc, px = 0, 0
                    else:
                        pc = perm_c
                        px = (ch + 4) & 7

                    seed_w = (w + c * 0x100) & 0xFFFFFFFF
                    seed_x = (x + c * 0x100) & 0xFFFFFFFF
                    sw = scgen_word(LFSR16(seed_w & 0xFFFF or 1), pc)
                    sx = scgen_word(LFSR16(seed_x & 0xFFFF or 1), px)

                    last_hc = 0
                    for bi in range(32):
                        ba = (sw >> bi) & 1
                        bb = (sx >> bi) & 1
                        _, last_hc = scc.step(ba, bb, True)

                    trace.append(_signed16(scc.scc_reg))
                    if last_hc:
                        high_corr_steps.append(step)
                    if not adversarial and last_hc:
                        bump_next = True

    return (
        np.arange(1, len(trace) + 1),
        np.array(trace),
        high_corr_steps,
        perm_switch_steps,
    )


def main() -> None:
    thr = float(THRESHOLD_Q1_14_DEFAULT)
    x1, y1, h1_adv, _ = run_cnn_trace(adversarial=True)
    x2, y2, h2, s2 = run_cnn_trace(adversarial=False)

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(x1, y1, label="Adversarial (perm=0 all SNG)", lw=1.2)
    ax.plot(x2, y2, label="XSC-managed (perm bumps on high_corr)", lw=1.2)
    ax.axhline(
        thr,
        color="k",
        ls="--",
        lw=0.8,
        label=f"high_corr |scc_reg| threshold ({thr:g} Q1.14)",
    )
    ax.axhline(-thr, color="k", ls="--", lw=0.8)
    for i, xm in enumerate(s2):
        ax.axvline(
            xm,
            color="green",
            alpha=0.35,
            lw=0.7,
            label="perm switch at SCDOT start" if i == 0 else "_nolegend_",
        )
    ax.set_xlabel("SCDOT step (1..72)")
    ax.set_ylabel("scc_reg (Q1.14, Pearson×16384)")
    ax.set_title("SCC runtime trace — CNN-MAC inner loop")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(True, ls=":", alpha=0.5)
    fig.tight_layout()
    outp = _SCRIPT.parent / "fig_scc_trace.pdf"
    fig.savefig(outp, format="pdf")
    plt.close()
    print(f"Saved {outp}")
    print(f"Adversarial high_corr events (steps): {len(h1_adv)} / 72")
    print(f"Managed high_corr events (steps): {len(h2)} / 72")
    print(f"Managed permutation switches (at SCDOT start): {len(s2)}")

    outd = _SCRIPT.parent / "out"
    outd.mkdir(exist_ok=True)
    with open(outd / "eval2_scc_trace.json", "w") as f:
        json.dump(
            {
                "threshold_q14": int(thr),
                "scc_reg_q14_naive": [float(v) for v in y1],
                "scc_reg_q14_managed": [float(v) for v in y2],
                "adversarial_high_corr_end_steps": h1_adv,
                "managed_high_corr_end_steps": h2,
                "managed_perm_switch_at_scdot_start_step": s2,
                "ylast_adversarial": float(y1[-1]),
                "ylast_managed": float(y2[-1]),
            },
            f,
            indent=2,
        )


if __name__ == "__main__":
    main()
