#!/bin/bash
cd /tmp/xsc_ver

# ── tb_sng.cpp ────────────────────────────────────────────────────────────
cat > tb_sng.cpp << 'EOF'
#include <cstdio>
#include <cstdint>
#include <cmath>
#include "Vsng_unit.h"
#include "verilated.h"

static int g_pass = 0, g_fail = 0;

void check(const char* name, bool cond, const char* detail = "") {
    if (cond) { printf("  PASS %s %s\n", name, detail); g_pass++; }
    else       { printf("  FAIL %s %s\n", name, detail); g_fail++; }
}

void tick(Vsng_unit* d, int n = 1) {
    for (int i = 0; i < n; i++) {
        d->clk = 0; d->eval();
        d->clk = 1; d->eval();
    }
}

void reset(Vsng_unit* d) {
    d->rst_n = 0; d->start = 0; d->seed = 0xDEAD; d->perm_sel = 0;
    tick(d, 4);
    d->rst_n = 1;
    tick(d, 1);
}

uint32_t get_bitstream(Vsng_unit* d, uint16_t seed, uint8_t perm) {
    d->seed = seed; d->perm_sel = perm; d->start = 1;
    tick(d, 1);
    d->start = 0;
    for (int i = 0; i < 64; i++) {
        tick(d, 1);
        if (d->valid) return d->bitstream;
    }
    return 0xDEADBEEF;
}

int main(int argc, char** argv) {
    VerilatedContext* ctx = new VerilatedContext;
    ctx->commandArgs(argc, argv);
    Vsng_unit* dut = new Vsng_unit{ctx};

    printf("\n=== SNG UNIT TESTS ===\n");

    uint32_t bs[8];
    for (int p = 0; p < 8; p++) {
        reset(dut);
        bs[p] = get_bitstream(dut, 0xDEAD, p);
        int ones = __builtin_popcount(bs[p]);
        char det[64];
        snprintf(det, sizeof(det), "(perm=%d ones=%d/32 bs=0x%08X)", p, ones, bs[p]);
        check("perm_bias", ones >= 11 && ones <= 21, det);
    }

    reset(dut);
    uint32_t zbs = get_bitstream(dut, 0x0000, 0);
    check("zero_seed_guard", zbs != 0 && zbs != 0xDEADBEEF,
          "(seed=0 output must be non-zero)");

    check("perm_differ_0_1", bs[0] != bs[1],
          "(perm 0 and 1 must differ for same seed)");

    uint32_t streams[8][256];
    for (int p = 0; p < 8; p++) {
        reset(dut);
        for (int c = 0; c < 256; c++)
            streams[p][c] = get_bitstream(dut, 0xDEAD + c, p);
    }
    double worst_scc = 0.0;
    for (int i = 0; i < 8; i++) {
        for (int j = i+1; j < 8; j++) {
            int cnt_a=0, cnt_b=0, cnt_ab=0;
            for (int c = 0; c < 256; c++) {
                cnt_a  += __builtin_popcount(streams[i][c]);
                cnt_b  += __builtin_popcount(streams[j][c]);
                cnt_ab += __builtin_popcount(streams[i][c] & streams[j][c]);
            }
            double pa = cnt_a/8192.0, pb = cnt_b/8192.0, pab = cnt_ab/8192.0;
            double denom = pa*(1-pa)*pb*(1-pb);
            if (denom > 1e-9) {
                double scc = (pab - pa*pb) / sqrt(denom);
                if (fabs(scc) > worst_scc) worst_scc = fabs(scc);
            }
        }
    }
    char scc_det[64];
    snprintf(scc_det, sizeof(scc_det),
             "(worst pairwise |SCC|=%.3f, limit=0.50)", worst_scc);
    check("pairwise_scc", worst_scc < 0.50, scc_det);

    printf("\nSNG: %d PASS  %d FAIL\n", g_pass, g_fail);
    delete dut; delete ctx;
    return g_fail > 0 ? 1 : 0;
}
EOF

# ── tb_scc.cpp ────────────────────────────────────────────────────────────
cat > tb_scc.cpp << 'EOF'
#include <cstdio>
#include <cstdint>
#include "Vscc_monitor.h"
#include "verilated.h"

static int g_pass = 0, g_fail = 0;

void check(const char* name, bool cond, const char* detail = "") {
    if (cond) { printf("  PASS %s %s\n", name, detail); g_pass++; }
    else       { printf("  FAIL %s %s\n", name, detail); g_fail++; }
}

void tick(Vscc_monitor* d) {
    d->clk = 0; d->eval();
    d->clk = 1; d->eval();
}

void reset(Vscc_monitor* d, uint16_t thr = 1638) {
    d->rst_n = 0; d->valid = 0;
    d->sample_a = 0; d->sample_b = 0;
    d->threshold = thr;
    for (int i = 0; i < 4; i++) tick(d);
    d->rst_n = 1;
    tick(d);
}

int main(int argc, char** argv) {
    VerilatedContext* ctx = new VerilatedContext;
    ctx->commandArgs(argc, argv);
    Vscc_monitor* dut = new Vscc_monitor{ctx};

    printf("\n=== SCC MONITOR TESTS ===\n");

    // Test A: independent streams — high_corr must stay 0 after warm-up
    reset(dut);
    dut->valid = 1;
    int spurious = 0;
    for (int i = 0; i < 200; i++) {
        uint32_t sa = 0x9E3779B9u * (uint32_t)i + 0x12345678u;
        uint32_t sb = 0x517CCB7Du * (uint32_t)i + 0xABCDEF01u;
        dut->sample_a = (sa >> 15) & 1;
        dut->sample_b = (sb >> 21) & 1;
        tick(dut);
        if (i >= 64 && dut->high_corr) spurious++;
    }
    check("independent_no_highcorr", spurious == 0,
          "(high_corr must stay 0 for independent streams)");

    // Test B: identical streams — high_corr must assert after warm-up
    reset(dut);
    dut->valid = 1;
    int fired_after = 0;
    for (int i = 0; i < 128; i++) {
        dut->sample_a = 1; dut->sample_b = 1;
        tick(dut);
        if (i >= 32 && dut->high_corr) { fired_after = i; break; }
    }
    check("identical_highcorr_fires", fired_after > 0,
          "(high_corr must assert after warm-up with identical streams)");

    // Test C: warm-up suppression — high_corr must be 0 for first 32 cycles
    reset(dut);
    dut->valid = 1;
    int early = 0;
    for (int i = 0; i < 32; i++) {
        dut->sample_a = 1; dut->sample_b = 1;
        tick(dut);
        if (dut->high_corr) { early = i+1; break; }
    }
    char det[64];
    snprintf(det, sizeof(det), "(asserted at cycle %d, must be 0)", early);
    check("warmup_suppressed", early == 0, det);

    // Test D: inverted streams — high_corr must assert (negative correlation)
    reset(dut);
    dut->valid = 1;
    int neg_fired = 0;
    for (int i = 0; i < 128; i++) {
        dut->sample_a = (i & 1);
        dut->sample_b = !(i & 1);
        tick(dut);
        if (i >= 32 && dut->high_corr) { neg_fired = 1; break; }
    }
    check("negative_corr_highcorr", neg_fired,
          "(high_corr must fire for anti-correlated streams)");

    // Test E: high threshold blocks high_corr
    // threshold is a direct input — drive 0x7FFF before reset so it takes effect
    reset(dut, 0x7FFF);
    dut->valid = 1;
    int blocked = 1;
    for (int i = 0; i < 200; i++) {
        dut->sample_a = 1; dut->sample_b = 1;
        tick(dut);
        if (dut->high_corr) { blocked = 0; break; }
    }
    check("high_threshold_blocks", blocked,
          "(max threshold must prevent high_corr)");

    printf("\nSCC: %d PASS  %d FAIL\n", g_pass, g_fail);
    delete dut; delete ctx;
    return g_fail > 0 ? 1 : 0;
}
EOF

# ── tb_scdot.cpp ──────────────────────────────────────────────────────────
cat > tb_scdot.cpp << 'EOF'
#include <cstdio>
#include <cstdint>
#include "Vscdot_unit.h"
#include "verilated.h"

static int g_pass = 0, g_fail = 0;

void check(const char* name, bool cond, const char* detail = "") {
    if (cond) { printf("  PASS %s %s\n", name, detail); g_pass++; }
    else       { printf("  FAIL %s %s\n", name, detail); g_fail++; }
}

void tick(Vscdot_unit* d) {
    d->clk = 0; d->eval();
    d->clk = 1; d->eval();
}

void reset(Vscdot_unit* d) {
    d->rst_n = 0; d->start_dot = 0; d->start_acc = 0;
    d->sync_clear = 0; d->rs1 = 0; d->rs2 = 0; d->high_corr = 0;
    for (int i = 0; i < 4; i++) tick(d);
    d->rst_n = 1; tick(d);
}

void clear_acc(Vscdot_unit* d) {
    d->sync_clear = 1; tick(d); d->sync_clear = 0; tick(d);
    tick(d);
}

uint32_t do_dot(Vscdot_unit* d, uint32_t a, uint32_t b, bool hc = false) {
    d->rs1 = a; d->rs2 = b; d->high_corr = hc;
    d->start_dot = 1;
    tick(d);
    d->start_dot = 0;
    tick(d);
    if (hc) tick(d);
    return d->result;
}

uint32_t do_acc(Vscdot_unit* d, uint32_t a) {
    d->rs1 = a;
    d->start_acc = 1;
    tick(d);
    d->start_acc = 0;
    tick(d);
    return d->result;
}

int main(int argc, char** argv) {
    VerilatedContext* ctx = new VerilatedContext;
    ctx->commandArgs(argc, argv);
    Vscdot_unit* dut = new Vscdot_unit{ctx};

    printf("\n=== SCDOT UNIT TESTS ===\n");

    // Test A: all-ones AND all-ones = 32
    reset(dut); clear_acc(dut);
    uint32_t r = do_dot(dut, 0xFFFFFFFF, 0xFFFFFFFF);
    char det[64]; snprintf(det, sizeof(det), "(got %u, expect 32)", r);
    check("allones_dot", r == 32, det);

    // Test B: zero AND anything = 0
    reset(dut); clear_acc(dut);
    r = do_dot(dut, 0x00000000, 0xFFFFFFFF);
    snprintf(det, sizeof(det), "(got %u, expect 0)", r);
    check("zero_dot", r == 0, det);

    // Test C: 8x accumulation = 128
    reset(dut); clear_acc(dut);
    for (int i = 0; i < 8; i++) do_dot(dut, 0xAAAAAAAA, 0xAAAAAAAA);
    snprintf(det, sizeof(det), "(got %u, expect 128)", dut->result);
    check("accumulate_8x", dut->result == 128, det);

    // Test D: SCDOT under high_corr still yields correct popcount (2-phase FSM)
    reset(dut); clear_acc(dut);
    uint32_t st = do_dot(dut, 0xFFFFFFFF, 0xFFFFFFFF, true);
    char det_hc[64];
    snprintf(det_hc, sizeof(det_hc), "(high-corr stall path got %u, expect 32)", st);
    check("dot_with_high_corr", st == 32, det_hc);
    dut->high_corr = 0;

    // Test E: SCACC — popcount of single operand
    reset(dut); clear_acc(dut);
    r = do_acc(dut, 0xF0F0F0F0);
    snprintf(det, sizeof(det), "(got %u, expect 16)", r);
    check("scacc_popcount", r == 16, det);

    printf("\nSCDOT: %d PASS  %d FAIL\n", g_pass, g_fail);
    delete dut; delete ctx;
    return g_fail > 0 ? 1 : 0;
}
EOF

echo "Testbenches written. Building..."

RTLDIR="/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl"
PKG="$RTLDIR/include/xsc_pkg.sv"
VFLAGS="--sv -Wno-TIMESCALEMOD -Wno-UNUSEDPARAM -Wno-VARHIDDEN -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-DECLFILENAME --error-limit 20"

echo ""
echo "=== BUILD SNG ==="
verilator --cc --exe --build $VFLAGS $PKG \
  $RTLDIR/sng_unit.sv tb_sng.cpp \
  --top-module sng_unit -o sim_sng 2>&1
[ -f obj_dir/sim_sng ] && ./obj_dir/sim_sng || echo "BUILD FAILED: sim_sng"

echo ""
echo "=== BUILD SCC ==="
verilator --cc --exe --build $VFLAGS $PKG \
  $RTLDIR/scc_monitor.sv tb_scc.cpp \
  --top-module scc_monitor -o sim_scc 2>&1
[ -f obj_dir/sim_scc ] && ./obj_dir/sim_scc || echo "BUILD FAILED: sim_scc"

echo ""
echo "=== BUILD SCDOT ==="
verilator --cc --exe --build $VFLAGS $PKG \
  $RTLDIR/scc_monitor.sv $RTLDIR/scdot_unit.sv tb_scdot.cpp \
  --top-module scdot_unit -o sim_scdot 2>&1
[ -f obj_dir/sim_scdot ] && ./obj_dir/sim_scdot || echo "BUILD FAILED: sim_scdot"

echo ""
echo "================================================"
echo "XSC v2 VERILATOR VERIFICATION SUMMARY"
echo "================================================"
