/*
 * XSC gem5 Benchmark: Stochastic Sigmoid (Bernstein degree-4)
 * gem5 SE mode — stdlib printf, return-from-main exit
 */

#include <stdio.h>
#include <stdint.h>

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
#endif

static inline uint32_t sw_popcount(uint32_t x) {
    x = x - ((x >> 1) & 0x55555555u);
    x = (x & 0x33333333u) + ((x >> 2) & 0x33333333u);
    return ((x + (x >> 4) & 0x0F0F0F0Fu) * 0x01010101u) >> 24;
}

static uint32_t sw_lfsr_step(uint32_t s) {
    uint32_t fb = s & 1; s >>= 1; if (fb) s ^= 0xB400u; return s;
}
static uint32_t sw_scgen(uint32_t seed, uint32_t perm) {
    if (!seed) seed = 1;
    uint32_t lfsr = seed & 0xFFFF, bits = 0;
    for (int k = 0; k < 32; k++) {
        uint32_t bit = 0;
        switch (perm & 7) {
            case 0: bit=(lfsr>>0)&1; break; case 1: bit=(lfsr>>3)&1; break;
            case 2: bit=(lfsr>>7)&1; break; case 3: bit=(lfsr>>11)&1; break;
            case 4: bit=((lfsr>>0)^(lfsr>>5))&1; break;
            case 5: bit=((lfsr>>2)^(lfsr>>9))&1; break;
            case 6: bit=((lfsr>>4)^(lfsr>>13))&1; break;
            case 7: bit=((lfsr>>6)^(lfsr>>15))&1; break;
        }
        bits |= (bit << k); lfsr = sw_lfsr_step(lfsr);
    }
    return bits;
}

/* Bernstein coefficients for sigmoid: σ(k/4)*256 */
static const uint8_t bernstein_sigma[5] = {128, 144, 159, 174, 187};
static const uint8_t binom4[5]          = {  1,   4,   6,   4,   1};

/* Software piecewise-linear sigmoid reference */
static uint32_t sigmoid_reference(uint8_t x) {
    int xi = (int)x - 128;
    if (xi < -64) return 32;
    if (xi < 64)  return (uint32_t)(128 + xi);
    return 224;
}

/* SW baseline: same loop structure, SW popcount */
static uint32_t sigmoid_baseline_sw(uint8_t x) {
    uint32_t result_acc = 0;
    for (int k = 0; k < 5; k++) {
        uint32_t term_acc = 0;
        for (int chunk = 0; chunk < 4; chunk++) {
            uint32_t sx = sw_scgen((uint32_t)x + chunk * 0x100, (uint32_t)(chunk % 8));
            uint32_t sc = sw_scgen((uint32_t)bernstein_sigma[k] + chunk * 0x100,
                                   (uint32_t)((chunk + 3) % 8));
            term_acc += sw_popcount(sx & sc);
        }
        result_acc += term_acc * binom4[k];
    }
    return result_acc;
}

/* Same 5×4 nest; inner = uint8×uint8 MAC (deterministic). */
static uint32_t sigmoid_baseline_det_mac(uint8_t x) {
    uint32_t result_acc = 0;
    for (int k = 0; k < 5; k++) {
        uint32_t term_acc = 0;
        const uint32_t p = (uint32_t)x * (uint32_t)bernstein_sigma[k];
#if defined(BASELINE_DET_VEC)
#pragma GCC unroll 4
#endif
        for (int chunk = 0; chunk < 4; chunk++)
            term_acc += p;
        result_acc += term_acc * binom4[k];
    }
    return result_acc;
}

#ifndef BASELINE
static uint32_t sigmoid_xsc(uint8_t x) {
    uint32_t result_acc = 0;
    for (int k = 0; k < 5; k++) {
        uint32_t term_acc = 0;
        for (int chunk = 0; chunk < 4; chunk++) {
            uint32_t sx = xsc_scgen((uint32_t)x + chunk * 0x100, (uint32_t)(chunk % 8));
            uint32_t sc = xsc_scgen((uint32_t)bernstein_sigma[k] + chunk * 0x100,
                                    (uint32_t)((chunk + 3) % 8));
            term_acc = xsc_scdot(sx, sc);
        }
        result_acc += term_acc * binom4[k];
    }
    return result_acc;
}
#endif

int main(void) {
    uint8_t test_pts[] = {0, 64, 128, 192, 255};
    for (int i = 0; i < 5; i++) {
        uint32_t ref = sigmoid_reference(test_pts[i]);
        printf("x=%-3d  ref=%-4u", test_pts[i], ref);
#if defined(BASELINE_DET) || defined(BASELINE_DET_VEC)
        uint32_t d = sigmoid_baseline_det_mac(test_pts[i]);
        printf("  det_mac=%-6u", d);
#elif defined(BASELINE)
        uint32_t sw = sigmoid_baseline_sw(test_pts[i]);
        printf("  baseline_sw=%-6u", sw);
#else
        uint32_t xsc = sigmoid_xsc(test_pts[i]);
        printf("  xsc=%-6u", xsc);
#endif
        printf("\n");
    }
#if !defined(BASELINE) && !defined(BASELINE_DET) && !defined(BASELINE_DET_VEC)
    printf("SCC estimate: %u\n", xsc_scrd());
#endif
    return 0;
}
