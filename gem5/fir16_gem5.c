/*
 * XSC gem5 Benchmark: 16-tap FIR Filter
 * gem5 SE mode version — uses stdlib printf, exits via return from main()
 *
 * Compile (XSC):
 *   riscv64-unknown-elf-gcc -march=rv64imac -mabi=lp64 -O2 \
 *     --specs=nosys.specs -o fir16_xsc_gem5.elf fir16_gem5.c
 * Compile (Baseline — no XSC instructions):
 *   riscv64-unknown-elf-gcc -march=rv64imac -mabi=lp64 -O2 \
 *     --specs=nosys.specs -DBASELINE -o fir16_base_gem5.elf fir16_gem5.c
 * Deterministic MAC (same nests), see run_benchmarks.py:
 *   -DBASELINE_DET / -DBASELINE_DET_VEC
 */

#include <stdio.h>
#include <stdint.h>

/* -------------------------------------------------------------------
 * XSC inline-asm wrappers
 * ------------------------------------------------------------------- */
#ifndef BASELINE

static inline uint32_t xsc_scgen(uint32_t seed, uint32_t perm) {
    uint32_t r;
    asm volatile(".insn r 0x0B, 0, 0, %0, %1, %2"
                 : "=r"(r) : "r"(seed), "r"(perm));
    return r;
}

static inline uint32_t xsc_scdot(uint32_t a, uint32_t b) {
    uint32_t r;
    asm volatile(".insn r 0x2B, 1, 0, %0, %1, %2"
                 : "=r"(r) : "r"(a), "r"(b));
    return r;
}

static inline uint32_t xsc_scrd(void) {
    uint32_t r;
    asm volatile(".insn r 0x0B, 2, 0, %0, x0, x0" : "=r"(r));
    return r;
}

#endif /* !BASELINE */

/* -------------------------------------------------------------------
 * Software popcount reference
 * ------------------------------------------------------------------- */
static inline uint32_t sw_popcount(uint32_t x) {
    x = x - ((x >> 1) & 0x55555555u);
    x = (x & 0x33333333u) + ((x >> 2) & 0x33333333u);
    return ((x + (x >> 4) & 0x0F0F0F0Fu) * 0x01010101u) >> 24;
}

/* -------------------------------------------------------------------
 * 16-tap FIR data
 * ------------------------------------------------------------------- */
static const uint8_t coeffs[16] = {
    8, 16, 32, 64, 96, 128, 160, 192,
    192, 160, 128, 96, 64, 32, 16, 8
};
static const uint8_t input_data[16] = {
    100, 150, 200, 180, 160, 140, 120, 100,
     80,  60,  40,  60,  80, 100, 120, 140
};

/* -------------------------------------------------------------------
 * Software LFSR + FIR (baseline — mimics XSC structure but in SW)
 * ------------------------------------------------------------------- */
static uint32_t sw_lfsr_step(uint32_t state) {
    uint32_t fb = state & 1;
    state >>= 1;
    if (fb) state ^= 0xB400u;
    return state;
}

static uint32_t sw_scgen(uint32_t seed, uint32_t perm) {
    if (!seed) seed = 1;
    uint32_t lfsr = seed & 0xFFFF;
    uint32_t bits = 0;
    for (int k = 0; k < 32; k++) {
        uint32_t bit = 0;
        switch (perm & 7) {
            case 0: bit = (lfsr >> 0) & 1; break;
            case 1: bit = (lfsr >> 3) & 1; break;
            case 2: bit = (lfsr >> 7) & 1; break;
            case 3: bit = (lfsr >> 11) & 1; break;
            case 4: bit = ((lfsr >> 0) ^ (lfsr >> 5))  & 1; break;
            case 5: bit = ((lfsr >> 2) ^ (lfsr >> 9))  & 1; break;
            case 6: bit = ((lfsr >> 4) ^ (lfsr >> 13)) & 1; break;
            case 7: bit = ((lfsr >> 6) ^ (lfsr >> 15)) & 1; break;
        }
        bits |= (bit << k);
        lfsr = sw_lfsr_step(lfsr);
    }
    return bits;
}

static uint32_t fir_reference(void) {
    uint32_t acc = 0;
    for (int i = 0; i < 16; i++)
        acc += (uint32_t)coeffs[i] * (uint32_t)input_data[i];
    return acc;
}

static uint32_t fir_baseline_sw(void) {
    /* Software simulation: same loop structure as XSC but uses SW popcount */
    uint32_t total_acc = 0;
    for (int tap = 0; tap < 16; tap++) {
        for (int chunk = 0; chunk < 8; chunk++) {
            uint32_t sc = sw_scgen((uint32_t)coeffs[tap] + chunk * 0x100,
                                   (uint32_t)((tap * 2) % 8));
            uint32_t sx = sw_scgen((uint32_t)input_data[tap] + chunk * 0x100,
                                   (uint32_t)((tap * 2 + 1) % 8));
            total_acc += sw_popcount(sc & sx);
        }
    }
    return total_acc;
}

/*
 * Deterministic MAC baseline: identical trip counts (16 taps × 8 chunks) as SW-SC / XSC,
 * but each inner step is a native uint8×uint8→32b multiply-add (DSP-style) instead of
 * stochastic AND+popcount. Measures "optimized conventional compute" on the same nest.
 */
static uint32_t fir_baseline_det_mac(void) {
    uint32_t total_acc = 0;
    for (int tap = 0; tap < 16; tap++) {
        const uint32_t ct = (uint32_t)coeffs[tap];
        const uint32_t xt = (uint32_t)input_data[tap];
        const uint32_t p = ct * xt;
#if defined(BASELINE_DET_VEC)
#pragma GCC unroll 8
#endif
        for (int chunk = 0; chunk < 8; chunk++)
            total_acc += p;
    }
    return total_acc;
}

#ifndef BASELINE
static uint32_t fir_xsc(void) {
    uint32_t total_acc = 0;
    for (int tap = 0; tap < 16; tap++) {
        for (int chunk = 0; chunk < 8; chunk++) {
            uint32_t sc = xsc_scgen((uint32_t)coeffs[tap] + chunk * 0x100,
                                    (uint32_t)((tap * 2) % 8));
            uint32_t sx = xsc_scgen((uint32_t)input_data[tap] + chunk * 0x100,
                                    (uint32_t)((tap * 2 + 1) % 8));
            total_acc = xsc_scdot(sc, sx);
        }
    }
    return total_acc;
}
#endif

int main(void) {
    volatile uint32_t ref = fir_reference();
    printf("FIR-16 Reference (binary): %u\n", ref);

#if defined(BASELINE_DET) || defined(BASELINE_DET_VEC)
    volatile uint32_t d = fir_baseline_det_mac();
    printf("FIR-16 Baseline (det-MAC): %u\n", d);
#elif defined(BASELINE)
    volatile uint32_t sw = fir_baseline_sw();
    printf("FIR-16 Baseline (SW-SC):   %u\n", sw);
#else
    volatile uint32_t xsc = fir_xsc();
    volatile uint32_t scc = xsc_scrd();
    printf("FIR-16 XSC result:         %u\n", xsc);
    printf("FIR-16 SCC estimate:       %u\n", scc);
#endif
    return 0;
}
