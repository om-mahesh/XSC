#!/usr/bin/env python3
"""
EVALUATION 5 — XSC op cycle breakdown (gem5-anchored analytical model).

Uses exact static counts from gem5 benchmark structure + rtl/scc_monitor.sv
serial SCC feed (32 samples/SCDOT) with measured high-corr bubbles (+1 cycle each).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
_ROOT = _SCRIPT.parent.parent
if str(_SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT.parent))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from xsc_rtl_model import LFSR16, SCCMonitorFullRange, THRESHOLD_Q1_14_DEFAULT, scgen_word

SCGEN_CYC = 32
SCDOT_BASE_CYC = 2
SCRD_CYC = 1
SCWT_CYC = 1
SCACC_CYC = 1
STALL_PER_HC_FEED = 1  # analytical bubble when high_corr during serialized SCC


def simulate_fir_xsc(threshold: int = THRESHOLD_Q1_14_DEFAULT):
    scc = SCCMonitorFullRange(threshold=threshold)
    n_scgen = n_scdot = n_scrd = n_scwt = n_scacc = 0
    scgen_c = scdot_c = scrd_c = scwt_c = scacc_c = 0
    stall_scdot = 0
    coeffs = [8, 16, 32, 64, 96, 128, 160, 192, 192, 160, 128, 96, 64, 32, 16, 8]
    inputs = [100, 150, 200, 180, 160, 140, 120, 100, 80, 60, 40, 60, 80, 100, 120, 140]
    for tap in range(16):
        for chunk in range(8):
            n_scgen += 2
            scgen_c += 2 * SCGEN_CYC
            pc = (tap * 2) % 8
            px = (tap * 2 + 1) % 8
            sw = scgen_word(LFSR16((coeffs[tap] + chunk * 0x100) & 0xFFFF or 1), pc)
            sx = scgen_word(LFSR16((inputs[tap] + chunk * 0x100) & 0xFFFF or 1), px)
            n_scdot += 1
            scdot_c += SCDOT_BASE_CYC
            any_hc = 0
            for bi in range(32):
                ba = (sw >> bi) & 1
                bb = (sx >> bi) & 1
                _, hc = scc.step(ba, bb, True)
                any_hc |= hc
            if any_hc and scc.sample_count >= 32:
                stall_scdot += STALL_PER_HC_FEED
    n_scrd += 1
    scrd_c += SCRD_CYC
    n_scwt += 1
    scwt_c += SCWT_CYC
    total = scgen_c + scdot_c + scrd_c + scwt_c + scacc_c + stall_scdot
    return {
        "scgen": scgen_c,
        "scdot": scdot_c,
        "stall_hc": stall_scdot,
        "scrd": scrd_c,
        "scwt": scwt_c,
        "scacc": scacc_c,
        "total_modeled": total,
        "n_scgen": n_scgen,
        "n_scdot": n_scdot,
        "stall_pct_of_scdot": 100.0 * stall_scdot / max(1, scdot_c + stall_scdot),
    }


def simulate_sigmoid_xsc(threshold: int = THRESHOLD_Q1_14_DEFAULT):
    scc = SCCMonitorFullRange(threshold=threshold)
    n_scrd = 0
    scgen_c = scdot_c = scrd_c = 0
    stall = 0
    bern = [128, 144, 159, 174, 187]
    pts = [0, 64, 128, 192, 255]
    n_scgen = n_scdot = 0
    for xv in pts:
        for k in range(5):
            for chunk in range(4):
                n_scgen += 2
                scgen_c += 2 * SCGEN_CYC
                sx = scgen_word(LFSR16((xv + chunk * 0x100) & 0xFFFF or 1), chunk % 8)
                sc = scgen_word(LFSR16((bern[k] + chunk * 0x100) & 0xFFFF or 1), (chunk + 3) % 8)
                n_scdot += 1
                scdot_c += SCDOT_BASE_CYC
                any_hc = 0
                for bi in range(32):
                    ba = (sx >> bi) & 1
                    bb = (sc >> bi) & 1
                    _, hc = scc.step(ba, bb, True)
                    any_hc |= hc
                if any_hc and scc.sample_count >= 32:
                    stall += STALL_PER_HC_FEED
    n_scrd += 1
    scrd_c += SCRD_CYC
    scwt_c = SCWT_CYC
    total = scgen_c + scdot_c + scrd_c + scwt_c + stall
    return {
        "scgen": scgen_c,
        "scdot": scdot_c,
        "stall_hc": stall,
        "scrd": scrd_c,
        "scwt": scwt_c,
        "scacc": 0,
        "total_modeled": total,
        "n_scgen": n_scgen,
        "n_scdot": n_scdot,
        "stall_pct_of_scdot": 100.0 * stall / max(1, scdot_c + stall),
    }


def simulate_cnn_scdot_stall_only(chunks: int, threshold: int = THRESHOLD_Q1_14_DEFAULT) -> int:
    """SCC stall bubbles for one SCDOT per (kh,kw,ch) — scales by `chunks` for full MAC."""
    scc = SCCMonitorFullRange(threshold=threshold)
    weights = [
        [[32, 64, 16, 48, 80, 112, 144, 176], [48, 96, 32, 64, 96, 128, 160, 192], [32, 64, 16, 48, 80, 112, 144, 176]],
        [[64, 128, 48, 96, 128, 160, 192, 224], [128, 192, 96, 160, 192, 224, 240, 248], [64, 128, 48, 96, 128, 160, 192, 224]],
        [[32, 64, 16, 48, 80, 112, 144, 176], [48, 96, 32, 64, 96, 128, 160, 192], [32, 64, 16, 48, 80, 112, 144, 176]],
    ]
    inp = [
        [[100, 150, 120, 200, 80, 160, 140, 100], [120, 180, 140, 220, 100, 180, 160, 120], [110, 160, 130, 210, 90, 170, 150, 110]],
        [[130, 190, 150, 230, 110, 190, 170, 130], [200, 240, 180, 250, 150, 220, 200, 180], [140, 200, 160, 240, 120, 200, 180, 140]],
        [[90, 140, 110, 190, 70, 150, 130, 90], [100, 150, 120, 200, 80, 160, 140, 100], [95, 145, 115, 195, 75, 155, 135, 95]],
    ]
    stall = 0
    for kh in range(3):
        for kw in range(3):
            for ch in range(8):
                for c in range(chunks):
                    w = weights[kh][kw][ch]
                    x = inp[kh][kw][ch]
                    pc = (kh * 3 + kw) % 8
                    px = (ch + 4) % 8
                    sw = scgen_word(LFSR16((w + c * 0x100) & 0xFFFF or 1), pc)
                    sx = scgen_word(LFSR16((x + c * 0x100) & 0xFFFF or 1), px)
                    any_hc = 0
                    for bi in range(32):
                        ba = (sw >> bi) & 1
                        bb = (sx >> bi) & 1
                        _, hc = scc.step(ba, bb, True)
                        any_hc |= hc
                    if any_hc and scc.sample_count >= 32:
                        stall += STALL_PER_HC_FEED
    return stall


def simulate_cnn_xsc(threshold: int = THRESHOLD_Q1_14_DEFAULT):
    full_chunks = 8
    n_cells = 3 * 3 * 8
    n_scgen = n_cells * full_chunks + n_cells * full_chunks
    n_scdot = n_cells * full_chunks
    stall = simulate_cnn_scdot_stall_only(chunks=full_chunks, threshold=threshold)
    scgen_c = n_scgen * SCGEN_CYC
    scdot_c = n_scdot * SCDOT_BASE_CYC
    scrd_c = SCRD_CYC
    scwt_c = SCWT_CYC
    n_scrd = 1
    total = scgen_c + scdot_c + scrd_c + scwt_c + stall
    return {
        "scgen": scgen_c,
        "scdot": scdot_c,
        "stall_hc": stall,
        "scrd": scrd_c,
        "scwt": scwt_c,
        "scacc": 0,
        "total_modeled": total,
        "n_scgen": n_scgen,
        "n_scdot": n_scdot,
        "stall_pct_of_scdot": 100.0 * stall / max(1, scdot_c + stall),
    }


def main() -> None:
    csv_path = _ROOT / "results" / "gem5_results.csv"
    if not csv_path.is_file():
        raise SystemExit(f"Missing {csv_path} — run Phase 3 gem5 sweep first.")
    df = pd.read_csv(csv_path)
    sims = {
        "FIR-16": simulate_fir_xsc(),
        "Sigmoid": simulate_sigmoid_xsc(),
        "CNN-MAC": simulate_cnn_xsc(),
    }

    labels = ["SCGEN", "SCDOT\n(base)", "SCRD", "SCWT", "SCACC", "high_corr\nstall"]
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.8), sharey=True)
    out_json = {}

    for ax, (_, row) in zip(axes, df.iterrows()):
        name = row["benchmark"]
        m = sims[name]
        gem5_x = float(row["xsc_cycles"])
        modeled = float(m["total_modeled"])
        scale = gem5_x / modeled if modeled > 0 else 1.0
        parts = np.array(
            [
                m["scgen"] * scale,
                m["scdot"] * scale,
                m["scrd"] * scale,
                m["scwt"] * scale,
                m["scacc"] * scale,
                m["stall_hc"] * scale,
            ],
            dtype=float,
        )
        other = max(0.0, gem5_x - parts.sum())
        stacks = np.concatenate([parts, [other]])
        lbls = labels + (["other\n(fetch/mem)"] if other > 1 else [])
        colors = ["#2a9d8f", "#457b9d", "#e9c46a", "#f4a261", "#9b5de5", "#e63946", "#cccccc"]
        bottom = 0.0
        for val, lab, c in zip(stacks, lbls, colors[: len(stacks)]):
            if val <= 0:
                continue
            pct = 100.0 * val / gem5_x
            short = lab.split("\n")[0].replace("_", " ")
            ax.bar(0, val, bottom=bottom, label=f"{short} {pct:.1f}%", color=c, width=0.65)
            bottom += val
        ax.set_xticks([0])
        ax.set_xticklabels([name])
        ax.set_ylabel("Cycles (scaled to gem5 XSC total)")
        ax.set_title(f"Model→gem5 anchor {scale:.3f}×")
        ax.grid(axis="y", ls=":", alpha=0.4)

    handles, labels_leg = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels_leg, loc="upper center", ncol=4, fontsize=7, bbox_to_anchor=(0.5, 1.18))
    fig.tight_layout()
    pdf = _SCRIPT.parent / "fig_instr_breakdown.pdf"
    fig.savefig(pdf, format="pdf", bbox_inches="tight")
    plt.close()
    print(f"Saved {pdf}")
    for name, m in sims.items():
        g = float(df.loc[df["benchmark"] == name, "xsc_cycles"].iloc[0])
        modeled = float(m["total_modeled"])
        scale = g / modeled if modeled > 0 else 1.0
        scdot_equiv = m["scdot"] * scale
        stall_c = m["stall_hc"] * scale
        scgen_c = m["scgen"] * scale
        p = lambda c: 100.0 * c / g
        print(
            f"{name}: % of gem5 XSC cycles — SCGEN {p(scgen_c):.2f}%  SCDOT(base) {p(scdot_equiv):.2f}%  "
            f"SCACC {p(m['scacc'] * scale):.2f}%  SCRD {p(m['scrd'] * scale):.2f}%  "
            f"SCWT {p(m['scwt'] * scale):.2f}%  high_corr stall {p(stall_c):.2f}%"
        )
        print(
            f"         stall / (SCDOT + stall) = {m['stall_pct_of_scdot']:.2f}% of SCDOT-equivalent work"
        )
        out_json[name] = {**m, "gem5_xsc_cycles": g, "scale_to_gem5": scale}

    outd = _SCRIPT.parent / "out"
    outd.mkdir(exist_ok=True)
    with open(outd / "eval5_instr.json", "w") as f:
        json.dump(out_json, f, indent=2)


if __name__ == "__main__":
    main()
