#!/usr/bin/env python3
"""
Regenerate paper/gem5_metrics.tex (performance, matrix tier geometry, EDP/energy
macros from xsc_perf + OpenSTA power) and refresh GEM5 table bodies in
paper/main.tex from gem5/results/benchmark_matrix.csv when %::SYNC markers exist.

Run after:
  cd gem5 && python3 run_benchmarks.py && python3 run_benchmark_matrix.py

Usage:
  python3 scripts/sync_paper_from_gem5.py
  python3 scripts/sync_paper_from_gem5.py --dry-run
"""

from __future__ import annotations

import argparse
import csv
import math
from datetime import datetime, timezone
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_MAIN = _REPO / "paper" / "main.tex"
_METRICS = _REPO / "paper" / "gem5_metrics.tex"
_PERF = _REPO / "gem5" / "results" / "xsc_perf.csv"
_MAT = _REPO / "gem5" / "results" / "benchmark_matrix.csv"
# Yosys + OpenSTA typical-corner totals (xsc_top), same run as Table~\ref{tab:synth}
_POWER_RPT = (
    _REPO
    / "openlane"
    / "runs"
    / "xsc_run"
    / "reports"
    / "synthesis"
    / "2-syn_sta.power.rpt"
)
_STA_CLK_HZ = 100e6
# Fall back to last known OpenSTA total if the report path moves (Watts).
_FALLBACK_XSC_PWR_W = 9.12e-3


def fmt_cycles(c: int) -> str:
    c = int(c)
    if c >= 10_000_000:
        s = f"{c / 1e6:.1f}M"
        return s.replace(".0M", "M") if s.endswith(".0M") else s
    if c >= 10_000:
        return f"{round(c / 1000)}k"
    return str(c)


def fmt_speedup(sp: float) -> str:
    """Two decimal places (matches paper tables)."""
    return f"{float(sp):.2f}"


def fmt_inst_pct(p: float) -> str:
    return f"{float(p):.1f}"


# Display labels in Table~\ref{tab:matrix-full} (short forms / TeX escapes)
_ROW_LABEL = {
    "micro_scgen": r"micro\_scgen",
    "micro_scdot": r"micro\_scdot",
    "micro_scacc": r"micro\_scacc",
    "micro_scrd_poll_1": r"scrd\_p1",
    "micro_scrd_poll_2": r"scrd\_p2",
    "micro_scrd_poll_4": r"scrd\_p4",
    "micro_scrd_poll_8": r"scrd\_p8",
    "micro_scrd_poll_16": r"scrd\_p16",
    "dot_16": r"dot\_16",
    "dot_64": r"dot\_64",
    "dot_256": r"dot\_256",
    "dot_1024": r"dot\_1024",
    "fir_8": r"fir\_8",
    "fir_16": r"fir\_16",
    "fir_32": r"fir\_32",
    "sigmoid": r"sigmoid",
    "matvec_16": r"matvec\_16",
    "fc_64": r"fc\_64",
    "fc_128": r"fc\_128",
    "conv_3x3_8": r"conv\_8",
    "conv_3x3_16": r"conv\_16",
    "cnn_mac_chain": r"cnn\_chain",
    "tiny_mlp": r"tiny\_mlp",
    "tiny_cnn": r"tiny\_cnn",
}


def row_label(name: str) -> str:
    return _ROW_LABEL.get(name, name.replace("_", r"\_"))


def geom_mean(values: list[float]) -> float:
    v = [x for x in values if x > 0]
    if not v:
        return 0.0
    return math.exp(sum(math.log(x) for x in v) / len(v))


def load_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def parse_sta_total_power_w(path: Path) -> float | None:
    """Parse ``Total ... <watts> 100.0%`` line from OpenSTA report_power."""
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        lp = line.strip()
        if lp.startswith("Total ") and lp.endswith("100.0%"):
            parts = lp.split()
            if len(parts) >= 5:
                try:
                    return float(parts[-2])
                except ValueError:
                    return None
    return None


def ref_trio_energy_edp(perf: dict) -> tuple[dict[str, float], float]:
    """Instruction-ratio and EDP-improvement factors for xsc_perf trio."""
    rows: dict[str, float] = {}
    edp_gains: list[float] = []
    for name in ("FIR-16", "Sigmoid", "CNN-MAC"):
        r = perf[name]
        bi, xi = int(float(r["base_insts"])), int(float(r["xsc_insts"]))
        bc, xc = int(float(r["base_cycles"])), int(float(r["xsc_cycles"]))
        inst_pct = 100.0 * xi / bi if bi else 0.0
        edp_ratio = (xi / bi) * (xc / bc) if bi and bc else 0.0
        edp_gain = 1.0 / edp_ratio if edp_ratio > 0 else 0.0
        tag = {"FIR-16": "FIR", "Sigmoid": "SIG", "CNN-MAC": "CNN"}[name]
        rows[f"inst_pct_{tag}"] = inst_pct
        rows[f"edp_{tag}"] = edp_gain
        edp_gains.append(edp_gain)
    return rows, geom_mean(edp_gains)


def replace_block(tex: str, name: str, new_body: str) -> str:
    beg = f"%::SYNC gem5 {name}\n"
    end = f"%::END_SYNC gem5 {name}\n"
    if beg not in tex or end not in tex:
        raise SystemExit(f"Missing sync markers for {name!r} in main.tex")
    i0 = tex.index(beg) + len(beg)
    i1 = tex.index(end)
    return tex[:i0] + new_body + tex[i1:]


def matrix_row_tex(r: dict) -> str:
    name = row_label(str(r["name"]))
    bc = int(float(r["base_cycles"]))
    xc = int(float(r["xsc_cycles"]))
    sp = float(r["speedup"])
    ir = float(r["inst_reduction_pct"])
    return (
        f"{name} & {fmt_cycles(bc)} & {fmt_cycles(xc)} & "
        f"{fmt_speedup(sp)} & {fmt_inst_pct(ir)} \\\\"
    )


def mat_left_tex(mat_by_id: dict[int, dict]) -> str:
    lines = [matrix_row_tex(mat_by_id[i]) for i in range(0, 8)]
    lines.append(r"\midrule")
    lines.append(r"\multicolumn{5}{@{}l}{\emph{Kernels}} \\")
    lines.append(r"\midrule")
    lines.extend(matrix_row_tex(mat_by_id[i]) for i in range(8, 12))
    return "\n".join(lines) + "\n"


def mat_right_tex(mat_by_id: dict[int, dict]) -> str:
    # Rows 12--16: fir_* , sigmoid, matvec (``Kernels / AI (cont.)'' header is static above).
    lines = [matrix_row_tex(mat_by_id[i]) for i in range(12, 17)]
    lines.append(r"\midrule")
    lines.append(r"\multicolumn{5}{@{}l}{\emph{AI-oriented}} \\")
    lines.append(r"\midrule")
    lines.extend(matrix_row_tex(mat_by_id[i]) for i in range(17, 24))
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not _PERF.is_file():
        raise SystemExit(f"Missing {_PERF} (run gem5/run_benchmarks.py)")
    if not _MAT.is_file():
        raise SystemExit(f"Missing {_MAT} (run gem5/run_benchmark_matrix.py)")

    perf = {r["benchmark"]: r for r in load_csv(_PERF)}
    for k in ("FIR-16", "Sigmoid", "CNN-MAC"):
        if k not in perf:
            raise SystemExit(f"xsc_perf.csv missing row {k!r}")

    mat = load_csv(_MAT)
    mat_by_id = {int(r["id"]): r for r in mat}
    if len(mat_by_id) != 24:
        raise SystemExit(f"benchmark_matrix.csv: need 24 rows, got {len(mat_by_id)}")

    order = ["FIR-16", "Sigmoid", "CNN-MAC"]

    def mean_ref_speedup() -> float:
        s = []
        for bn in order:
            r = perf[bn]
            s.append(float(r["base_cycles"]) / float(r["xsc_cycles"]))
        return sum(s) / len(s)

    def mean_ref_inst_red() -> float:
        acc = []
        for bn in order:
            r = perf[bn]
            bi, xi = int(float(r["base_insts"])), int(float(r["xsc_insts"]))
            acc.append((1.0 - xi / bi) * 100)
        return sum(acc) / len(acc)

    m_sp = mean_ref_speedup()
    m_ir = mean_ref_inst_red()
    cnn_sp = float(perf["CNN-MAC"]["base_cycles"]) / float(perf["CNN-MAC"]["xsc_cycles"])

    def tier_geo(lo: int, hi: int) -> float:
        return geom_mean([float(mat_by_id[i]["speedup"]) for i in range(lo, hi + 1)])

    # Tiers align with Table~\ref{tab:bench-matrix-defs} panels A/B/C:
    # A: instruction + SCRD (0--7), B: kernels through matvec (8--16), C: AI (17--23).
    geo_a = tier_geo(0, 7)
    geo_b = tier_geo(8, 16)
    geo_c = tier_geo(17, 23)
    geo_all = geom_mean([float(r["speedup"]) for r in mat])
    mean_ir_mat = sum(float(r["inst_reduction_pct"]) for r in mat) / len(mat)

    # Reference baseline table body
    fr, sg, cn = perf["FIR-16"], perf["Sigmoid"], perf["CNN-MAC"]
    ref_body = (
        f"FIR-16  & {fmt_cycles(int(float(fr['base_cycles'])))} & "
        f"{fmt_cycles(int(float(fr['det_cycles'])))} & "
        f"{fmt_cycles(int(float(fr['detvec_cycles'])))} & "
        f"{fmt_cycles(int(float(fr['xsc_cycles'])))} \\\\\n"
        f"Sigmoid & {fmt_cycles(int(float(sg['base_cycles'])))} & "
        f"{fmt_cycles(int(float(sg['det_cycles'])))} & "
        f"{fmt_cycles(int(float(sg['detvec_cycles'])))} & "
        f"{fmt_cycles(int(float(sg['xsc_cycles'])))} \\\\\n"
        f"CNN-MAC & {fmt_cycles(int(float(cn['base_cycles'])))} & "
        f"{fmt_cycles(int(float(cn['det_cycles'])))} & "
        f"{fmt_cycles(int(float(cn['detvec_cycles'])))} & "
        f"{fmt_cycles(int(float(cn['xsc_cycles'])))} \\\\\n"
    )
    cap_inst = (
        f"Inst.\\ counts (k): FIR {round(int(float(fr['base_insts']))/1000)}/"
        f"{round(int(float(fr['det_insts']))/1000)}/"
        f"{round(int(float(fr['xsc_insts']))/1000)}; "
        f"Sig.\\ {round(int(float(sg['base_insts']))/1000)}/"
        f"{round(int(float(sg['det_insts']))/1000)}/"
        f"{round(int(float(sg['xsc_insts']))/1000)}; "
        f"CNN {round(int(float(cn['base_insts']))/1000)}/"
        f"{round(int(float(cn['det_insts']))/1000)}/"
        f"{round(int(float(cn['xsc_insts']))/1000)}."
    )
    ref_caption = (
        f"\\caption{{Reference trio: standalone ELFs (\\texttt{{fir16\\_gem5.c}}, "
        f"\\texttt{{sigmoid\\_gem5.c}}, \\texttt{{cnn\\_mac\\_gem5.c}}), one invocation each---"
        f"\\emph{{different}} from matrix \\texttt{{benchmark\\_matrix\\_gem5.c}} "
        f"(Table~\\ref{{tab:matrix-full}}). k\\,cycles; MinorCPU. "
        f"Detv\\,=\\,\\texttt{{-O3}}+unroll (ILP proxy; no RVV). {cap_inst} "
        f"CSV: \\texttt{{gem5/results/xsc\\_perf.csv}}.}}"
    )

    mat_cap = (
        f"\\caption{{gem5 MinorCPU matrix (\\texttt{{benchmark\\_matrix\\_gem5.c}}, "
        f"\\texttt{{OUTER\\_REPEAT}}=24): baseline vs.\\ XSC cycles (RV64). "
        f"\\emph{{Not}} comparable in raw cycles to standalone reference trio ELFs "
        f"(Table~\\ref{{tab:perf}}). Two-column layout: rows 0--11 (left), 12--23 (right). "
        f"CSV: \\texttt{{gem5/results/benchmark\\_matrix.csv}}. "
        f"Geometric-mean speedups by tier: A {geo_a:.2f}$\\times$, B {geo_b:.2f}$\\times$, C {geo_c:.2f}$\\times$; "
        f"all {geo_all:.2f}$\\times$.}}"
    )

    # Mini-fig table (k cycles)
    fig_lines = []
    for bn in order:
        r = perf[bn]
        bck = int(float(r["base_cycles"])) // 1000
        xck = int(float(r["xsc_cycles"])) // 1000
        sp = float(r["base_cycles"]) / float(r["xsc_cycles"])
        ir = (1 - int(float(r["xsc_insts"])) / int(float(r["base_insts"]))) * 100
        short = {"FIR-16": "FIR", "Sigmoid": "Sig", "CNN-MAC": "CNN"}[bn]
        fig_lines.append(
            f"{short} & {bck}k & {xck}k & {fmt_speedup(sp)} & {round(ir)}\\% \\\\"
        )
    fig_lines.append(r"\midrule")
    fig_lines.append(
        f"\\textbf{{Mn.}} & & & \\textbf{{{m_sp:.2f}}} & \\textbf{{{round(m_ir)}\\%}} \\\\"
    )
    fig_body = "\n".join(fig_lines) + "\n"

    vs_det: list[float] = []
    for i in range(17, 24):
        v_raw = (mat_by_id[i].get("speedup_vs_det_mac") or "").strip()
        if v_raw:
            vs_det.append(float(v_raw))
    geo_c_vs_det = geom_mean(vs_det) if len(vs_det) == 7 else None

    pwr_w = parse_sta_total_power_w(_POWER_RPT)
    if pwr_w is None:
        pwr_w = _FALLBACK_XSC_PWR_W
    emap, edp_geo = ref_trio_energy_edp(perf)
    xc_cnn = int(float(perf["CNN-MAC"]["xsc_cycles"]))
    pj_per_clk = (pwr_w / _STA_CLK_HZ) * 1e12
    naive_macro_uj = (pwr_w * xc_cnn / _STA_CLK_HZ) * 1e6

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    metrics_tex = f"""% Auto-generated by scripts/sync_paper_from_gem5.py ({ts})
% Sources: gem5/results/xsc_perf.csv, gem5/results/benchmark_matrix.csv
\\providecommand{{\\GFMeanRefSpeedup}}{{{m_sp:.2f}}}
\\providecommand{{\\GFMeanRefInstRed}}{{{m_ir:.1f}}}
\\providecommand{{\\GFCnnMacSpeedup}}{{{cnn_sp:.2f}}}
\\providecommand{{\\GFGemGeoA}}{{{geo_a:.2f}}}
\\providecommand{{\\GFGemGeoB}}{{{geo_b:.2f}}}
\\providecommand{{\\GFGemGeoC}}{{{geo_c:.2f}}}
\\providecommand{{\\GFGemGeoAll}}{{{geo_all:.2f}}}
\\providecommand{{\\GFGemMeanInstRed}}{{{mean_ir_mat:.1f}}}
"""
    metrics_tex += (
        "% Energy: gem5 instruction/cycle EDP proxy on reference trio + STA power "
        f"({ _POWER_RPT.name })\n"
        f"\\providecommand{{\\GFREFEDPGeo}}{{{edp_geo:.2f}}}\n"
        f"\\providecommand{{\\GFREFIxFIR}}{{{emap['inst_pct_FIR']:.1f}}}\n"
        f"\\providecommand{{\\GFREFIxSIG}}{{{emap['inst_pct_SIG']:.1f}}}\n"
        f"\\providecommand{{\\GFREFIxCNN}}{{{emap['inst_pct_CNN']:.1f}}}\n"
        f"\\providecommand{{\\GFREFEDPFIR}}{{{emap['edp_FIR']:.2f}}}\n"
        f"\\providecommand{{\\GFREFEDPSIG}}{{{emap['edp_SIG']:.2f}}}\n"
        f"\\providecommand{{\\GFREFEDPCNN}}{{{emap['edp_CNN']:.2f}}}\n"
    )
    metrics_tex += (
        f"\\providecommand{{\\GFXSCMacroPTotalMw}}{{{pwr_w * 1000:.2f}}}\n"
        f"\\providecommand{{\\GFXSCMacroPJPerClk}}{{{pj_per_clk:.0f}}}\n"
        f"\\providecommand{{\\GFREFCNNMacroBoundUJ}}{{{naive_macro_uj:.1f}}}\n"
    )

    if geo_c_vs_det is not None:
        metrics_tex += "\\providecommand{\\GFGemGeoCvsDetHas}{1}\n"
        metrics_tex += (
            f"\\providecommand{{\\GFGemGeoCvsDet}}{{{geo_c_vs_det:.2f}}}\n"
        )
    else:
        metrics_tex += "\\providecommand{\\GFGemGeoCvsDetHas}{0}\n"
        metrics_tex += (
            "% AI-tier det-MAC/XSC: re-run gem5/run_benchmark_matrix.py "
            "(builds *_det.elf for id>=17), then re-run this script.\n"
        )

    if args.dry_run:
        print(metrics_tex)
        print("--- ref body ---\n", ref_body)
        return

    _METRICS.write_text(metrics_tex, encoding="utf-8")
    print(f"Wrote {_METRICS}")

    try:
        tex = _MAIN.read_text(encoding="utf-8")
        tex = replace_block(tex, "ref_baseline_rows", ref_body)
        tex = replace_block(tex, "ref_baseline_caption", ref_caption + "\n")
        tex = replace_block(tex, "matrix_cap", mat_cap + "\n")
        tex = replace_block(tex, "matrix_left", mat_left_tex(mat_by_id))
        tex = replace_block(tex, "matrix_right", mat_right_tex(mat_by_id))
        tex = replace_block(tex, "fig_minitable", fig_body)
        tex = replace_block(
            tex,
            "tier_summary",
            (
                f"\\textbf{{Tier summaries.}} Geometric-mean speedups: instruction-tier (panel~A) "
                f"\\textbf{{\\GFGemGeoA$\\times$}}; kernel-tier (panel~B) \\textbf{{\\GFGemGeoB$\\times$}}; "
                f"AI-tier (panel~C) \\textbf{{\\GFGemGeoC$\\times$}}; all twenty-four workloads "
                f"\\textbf{{\\GFGemGeoAll$\\times$}}, with \\textbf{{\\GFGemMeanInstRed\\%}} arithmetic-mean instruction reduction. "
                "SCRD polling ($k{=}16$) can slightly favour the baseline vs.\\ XSC (Table~\\ref{tab:matrix-full}).\n"
            ),
        )
        foot = (
            "\\noindent\\footnotesize\\textit{Reference kernels.} Fig.~\\ref{fig:ref_trio_speedup} focuses on SW-SC vs.\\ XSC; deterministic MAC cycles are in Table~\\ref{tab:ref_baselines}. "
            "Matrix rows are from \\texttt{benchmark\\_matrix\\_gem5.c} (24$\\times$ outer repeat) and are not the same programs/trip counts as the standalone reference ELFs (Table~\\ref{tab:perf}). "
            "Arithmetic-mean speedup vs.\\ SW-SC: \\GFMeanRefSpeedup$\\times$ (\\GFMeanRefInstRed\\% instruction drop); "
            "CNN-MAC \\GFCnnMacSpeedup$\\times$.\n"
        )
        tex = replace_block(tex, "ref_kernel_footnote", foot)
        _MAIN.write_text(tex, encoding="utf-8")
        print(f"Updated {_MAIN}")
    except SystemExit as e:
        import sys
        print(f"Skipping main.tex automation ({e}); metrics-only sync OK.", file=sys.stderr)


if __name__ == "__main__":
    main()
