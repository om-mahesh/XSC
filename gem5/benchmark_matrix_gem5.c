/*
 * benchmark_matrix_gem5.c — Full XSC benchmark matrix for gem5 SE (paper Table).
 *
 * Build (example):
 *   riscv64-linux-gnu-gcc -march=rv64gc -mabi=lp64d -O2 -static -I. \
 *       -DBENCH_ID=0 -o bench_mat_00_xsc.elf benchmark_matrix_gem5.c
 *   riscv64-linux-gnu-gcc ... -DBENCH_ID=0 -DBASELINE -o bench_mat_00_base.elf ...
 *   riscv64-linux-gnu-gcc ... -DBENCH_ID=0 -DBASELINE_SWSC_OPT -o bench_mat_00_opt.elf ...
 *   riscv64-linux-gnu-gcc ... -DBENCH_ID=17 -DBASELINE_DET -o bench_mat_17_det.elf ...  (AI-tier only)
 *
 * BENCH_ID values: see benchmark_matrix_ids.h
 */

#include <stdio.h>
#include <stdint.h>

#include "benchmark_matrix_ids.h"

#ifndef BENCH_ID
#define BENCH_ID B_MICRO_SCGEN
#endif

#ifndef OUTER_REPEAT
#define OUTER_REPEAT 24
#endif

/* XSC fast path unless software stochastic or deterministic variants are selected. */
#if !defined(BASELINE) && !defined(BASELINE_SWSC_OPT) && !defined(BASELINE_DET) && !defined(BASELINE_HIDDEN)
#define XSC_BUILD 1
#else
#define XSC_BUILD 0
#endif

/* -------------------------------------------------------------------------- */
#if XSC_BUILD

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

static inline uint32_t xsc_scacc(uint32_t a) {
    uint32_t r;
    asm volatile(".insn r 0x0B, 1, 0, %0, %1, x0" : "=r"(r) : "r"(a));
    return r;
}

static inline uint32_t xsc_scrd(void) {
    uint32_t r;
    asm volatile(".insn r 0x0B, 2, 0, %0, x0, x0" : "=r"(r));
    return r;
}

#endif /* XSC_BUILD */

/* -------------------------------------------------------------------------- */
static inline uint32_t sw_popcount(uint32_t x) {
    x = x - ((x >> 1) & 0x55555555u);
    x = (x & 0x33333333u) + ((x >> 2) & 0x33333333u);
    x = (x + (x >> 4)) & 0x0F0F0F0Fu;
    return (x * 0x01010101u) >> 24;
}

static inline uint32_t sw_popcount_opt(uint32_t x) {
#if defined(__GNUC__) || defined(__clang__)
    return (uint32_t)__builtin_popcount(x);
#else
    return sw_popcount(x);
#endif
}

static uint32_t sw_lfsr_step(uint32_t state) {
    uint32_t fb = state & 1;
    state >>= 1;
    if (fb) state ^= 0xB400u;
    return state & 0xFFFFu;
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
        case 4: bit = ((lfsr >> 0) ^ (lfsr >> 5)) & 1; break;
        case 5: bit = ((lfsr >> 2) ^ (lfsr >> 9)) & 1; break;
        case 6: bit = ((lfsr >> 4) ^ (lfsr >> 13)) & 1; break;
        case 7: bit = ((lfsr >> 6) ^ (lfsr >> 15)) & 1; break;
        }
        bits |= (bit << k);
        lfsr = sw_lfsr_step(lfsr);
    }
    return bits;
}

static uint32_t sw_scgen_opt(uint32_t seed, uint32_t perm) {
    static const uint8_t sh_lut[4] = {0, 3, 7, 11};
    uint32_t p = perm & 7u;
    if (!seed) seed = 1;
    uint32_t lfsr = seed & 0xFFFFu;
    uint32_t bits = 0;
    if (p < 4u) {
        uint32_t sh = (uint32_t)sh_lut[p];
        for (int k = 0; k < 32; k++) {
            bits |= (((lfsr >> sh) & 1u) << k);
            lfsr = sw_lfsr_step(lfsr);
        }
        return bits;
    }
    for (int k = 0; k < 32; k++) {
        uint32_t bit = 0;
        switch (p) {
        case 4u: bit = ((lfsr >> 0) ^ (lfsr >> 5)) & 1u; break;
        case 5u: bit = ((lfsr >> 2) ^ (lfsr >> 9)) & 1u; break;
        case 6u: bit = ((lfsr >> 4) ^ (lfsr >> 13)) & 1u; break;
        default: bit = ((lfsr >> 6) ^ (lfsr >> 15)) & 1u; break;
        }
        bits |= (bit << k);
        lfsr = sw_lfsr_step(lfsr);
    }
    return bits;
}

#if defined(BASELINE_HIDDEN)
static inline uint32_t sw_corr_score32(uint32_t sa, uint32_t sb) {
    /* Correlation proxy: |32*pab - pa*pb| in integer domain. */
    uint32_t pa = sw_popcount_opt(sa);
    uint32_t pb = sw_popcount_opt(sb);
    uint32_t pab = sw_popcount_opt(sa & sb);
    int32_t n = (int32_t)(32u * pab) - (int32_t)(pa * pb);
    return (uint32_t)(n < 0 ? -n : n);
}

static uint32_t dot_stochastic_hidden(uint32_t seed_a, uint32_t seed_b,
                                      uint32_t perm_a_init, uint32_t perm_b_init) {
    uint32_t acc = 0;
    uint32_t perm_a = perm_a_init & 7u;
    uint32_t perm_b = perm_b_init & 7u;
    /* Tuned as a software proxy for hardware thresholding in Q1.14 monitor logic. */
    const uint32_t corr_thresh = 28u;
    for (int w = 0; w < 8; w++) {
        uint32_t sa = sw_scgen_opt(seed_a + (uint32_t)(w * 0x100u), perm_a);
        uint32_t sb = sw_scgen_opt(seed_b + (uint32_t)(w * 0x100u), perm_b);
        acc += sw_popcount_opt(sa & sb);
        if (sw_corr_score32(sa, sb) > corr_thresh) {
            perm_a = (perm_a + 1u) & 7u;
            perm_b = (perm_b + 1u) & 7u;
        }
    }
    return acc;
}
#endif

#if defined(BASELINE_SWSC_OPT)
#define SW_SCGEN(seed, perm) sw_scgen_opt((seed), (perm))
#define SW_POPCOUNT(x) sw_popcount_opt((x))
#else
#define SW_SCGEN(seed, perm) sw_scgen((seed), (perm))
#define SW_POPCOUNT(x) sw_popcount((x))
#endif

/* 256-bit stochastic slice = 8 words */
#define STREAM_WORDS 8

static uint32_t dot_stochastic_xsc(uint32_t seed_a, uint32_t seed_b,
                                   uint32_t perm_a, uint32_t perm_b) {
#if XSC_BUILD
    uint32_t acc = 0;
    for (int w = 0; w < STREAM_WORDS; w++) {
        uint32_t sa = xsc_scgen(seed_a + (uint32_t)(w * 0x100u), perm_a);
        uint32_t sb = xsc_scgen(seed_b + (uint32_t)(w * 0x100u), perm_b);
        acc = xsc_scdot(sa, sb);
    }
    return acc;
#elif defined(BASELINE_DET)
    uint32_t acc = 0;
    for (int w = 0; w < STREAM_WORDS; w++) {
        uint8_t va = (uint8_t)(seed_a + (uint32_t)(w * 0x100u));
        uint8_t vb = (uint8_t)(seed_b + (uint32_t)(w * 0x100u));
        acc += (uint32_t)va * (uint32_t)vb;
    }
    return acc;
#else
#if defined(BASELINE_HIDDEN)
    return dot_stochastic_hidden(seed_a, seed_b, perm_a, perm_b);
#else
    uint32_t acc = 0;
    for (int w = 0; w < STREAM_WORDS; w++) {
        uint32_t sa = SW_SCGEN(seed_a + (uint32_t)(w * 0x100u), perm_a);
        uint32_t sb = SW_SCGEN(seed_b + (uint32_t)(w * 0x100u), perm_b);
        acc += SW_POPCOUNT(sa & sb);
    }
    return acc;
#endif
#endif
}

/* Dot product with stream length L bits => ceil(L/32) words */
static uint32_t dot_len_xsc(unsigned bits_len, uint32_t base_seed, int repeat) {
    unsigned words = (bits_len + 31u) / 32u;
#if XSC_BUILD
    uint32_t acc = 0;
    for (int r = 0; r < repeat; r++) {
        for (unsigned w = 0; w < words; w++) {
            uint32_t sa = xsc_scgen(base_seed + w * 0x200u + (uint32_t)r * 0x10000u,
                                    w & 7u);
            uint32_t sb = xsc_scgen(base_seed + w * 0x200u + 0x100u + (uint32_t)r * 0x10000u,
                                    (w + 3u) & 7u);
            acc = xsc_scdot(sa, sb);
        }
    }
    return acc;
#else
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        uint32_t acc = 0;
        for (unsigned w = 0; w < words; w++) {
            uint32_t sa = SW_SCGEN(base_seed + w * 0x200u + (uint32_t)r * 0x10000u,
                                   w & 7u);
            uint32_t sb = SW_SCGEN(base_seed + w * 0x200u + 0x100u + (uint32_t)r * 0x10000u,
                                   (w + 3u) & 7u);
            acc += SW_POPCOUNT(sa & sb);
        }
        sum += acc;
    }
    return sum;
#endif
}

static uint8_t coeff_pat(int i, int n) {
    int m = n / 2;
    if (i < m) return (uint8_t)(8u + (unsigned)i * (248u / (unsigned)(m > 0 ? m : 1)));
    return (uint8_t)(8u + (unsigned)(n - 1 - i) * (248u / (unsigned)(n - m)));
}

static uint8_t input_pat(int i) {
    return (uint8_t)(40u + (unsigned)(i * 13 % 200));
}

static uint32_t fir_ntaps_xsc(unsigned n, int repeat) {
#if XSC_BUILD
    uint32_t acc = 0;
    for (int r = 0; r < repeat; r++) {
        for (unsigned tap = 0; tap < n; tap++) {
            uint8_t c = coeff_pat((int)tap, (int)n);
            uint8_t x = input_pat((int)tap + r * 17);
            for (int w = 0; w < STREAM_WORDS; w++) {
                uint32_t sc = xsc_scgen((uint32_t)c + (uint32_t)(w * 0x100) + (uint32_t)r * 0x1000u,
                                        (unsigned)((tap * 2u) % 8u));
                uint32_t sx = xsc_scgen((uint32_t)x + (uint32_t)(w * 0x100) + (uint32_t)r * 0x1000u,
                                        (unsigned)((tap * 2u + 1u) % 8u));
                acc = xsc_scdot(sc, sx);
            }
        }
    }
    return acc;
#else
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        uint32_t acc = 0;
        for (unsigned tap = 0; tap < n; tap++) {
            uint8_t c = coeff_pat((int)tap, (int)n);
            uint8_t x = input_pat((int)tap + r * 17);
            for (int w = 0; w < STREAM_WORDS; w++) {
                uint32_t sc = SW_SCGEN((uint32_t)c + (uint32_t)(w * 0x100) + (uint32_t)r * 0x1000u,
                                       (unsigned)((tap * 2u) % 8u));
                uint32_t sx = SW_SCGEN((uint32_t)x + (uint32_t)(w * 0x100) + (uint32_t)r * 0x1000u,
                                       (unsigned)((tap * 2u + 1u) % 8u));
                acc += SW_POPCOUNT(sc & sx);
            }
        }
        sum += acc;
    }
    return sum;
#endif
}

static const uint8_t bernstein_sigma[5] = {128, 144, 159, 174, 187};
static const uint8_t binom4[5] = {1, 4, 6, 4, 1};

static uint32_t sigmoid_one_xsc(uint8_t x) {
#if XSC_BUILD
    uint32_t result_acc = 0;
    for (int k = 0; k < 5; k++) {
        for (int chunk = 0; chunk < 4; chunk++) {
            uint32_t sx = xsc_scgen((uint32_t)x + (uint32_t)(chunk * 0x100),
                                    (unsigned)(chunk % 8));
            uint32_t sc = xsc_scgen((uint32_t)bernstein_sigma[k] + (uint32_t)(chunk * 0x100),
                                    (unsigned)((chunk + 3) % 8));
            result_acc = xsc_scdot(sx, sc);
        }
    }
    return result_acc;
#else
    uint32_t result_acc = 0;
    for (int k = 0; k < 5; k++) {
        uint32_t term_acc = 0;
        for (int chunk = 0; chunk < 4; chunk++) {
            uint32_t sx = SW_SCGEN((uint32_t)x + (uint32_t)(chunk * 0x100),
                                   (unsigned)(chunk % 8));
            uint32_t sc = SW_SCGEN((uint32_t)bernstein_sigma[k] + (uint32_t)(chunk * 0x100),
                                   (unsigned)((chunk + 3) % 8));
            term_acc += SW_POPCOUNT(sx & sc);
        }
        result_acc += term_acc * (uint32_t)binom4[k];
    }
    return result_acc;
#endif
}

static uint32_t matvec16_xsc(int repeat) {
#if XSC_BUILD
    uint32_t acc = 0;
    for (int r = 0; r < repeat; r++) {
        for (int i = 0; i < 16; i++) {
            for (int j = 0; j < 16; j++) {
                uint32_t seed_a = 0x100u ^ (uint32_t)(i * 31 + j * 17 + r * 59);
                uint32_t seed_b = 0x200u ^ (uint32_t)(i * 19 + j * 23 + r * 61);
                for (int w = 0; w < STREAM_WORDS; w++) {
                    uint32_t sa = xsc_scgen(seed_a + (uint32_t)(w * 0x100), (unsigned)(i & 7));
                    uint32_t sb = xsc_scgen(seed_b + (uint32_t)(w * 0x100), (unsigned)(j & 7));
                    acc = xsc_scdot(sa, sb);
                }
            }
        }
    }
    return acc;
#else
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        for (int i = 0; i < 16; i++) {
            for (int j = 0; j < 16; j++) {
                uint32_t seed_a = 0x100u ^ (uint32_t)(i * 31 + j * 17 + r * 59);
                uint32_t seed_b = 0x200u ^ (uint32_t)(i * 19 + j * 23 + r * 61);
                sum += dot_stochastic_xsc(seed_a, seed_b, (uint32_t)(i & 7), (uint32_t)(j & 7));
            }
        }
    }
    return sum;
#endif
}

static uint8_t fc_w(int r, int c, int dim) {
    return (uint8_t)((r * 31 + c * 17 + dim) & 0xFF);
}

static uint8_t fc_x(int j, int dim) {
    (void)dim;
    return (uint8_t)(20u + (unsigned)(j * 11 % 220));
}

static uint32_t fc_layer_xsc(int dim, int repeat) {
#if XSC_BUILD
    uint32_t acc = 0;
    for (int r = 0; r < repeat; r++) {
        for (int i = 0; i < dim; i++) {
            for (int j = 0; j < dim; j++) {
                uint8_t w = fc_w(i, j, dim);
                uint8_t xv = fc_x(j + r, dim);
                for (int wn = 0; wn < STREAM_WORDS; wn++) {
                    uint32_t swv = xsc_scgen((uint32_t)w + (uint32_t)(wn * 0x100),
                                             (unsigned)((i + j + r) % 8));
                    uint32_t sxv = xsc_scgen((uint32_t)xv + (uint32_t)(wn * 0x100),
                                             (unsigned)((j + 4) % 8));
                    acc = xsc_scdot(swv, sxv);
                }
            }
        }
    }
    return acc;
#elif defined(BASELINE_DET)
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        uint32_t acc = 0;
        for (int i = 0; i < dim; i++) {
            for (int j = 0; j < dim; j++) {
                uint8_t w = fc_w(i, j, dim);
                uint8_t xv = fc_x(j + r, dim);
                uint32_t p = (uint32_t)w * (uint32_t)xv;
                for (int wn = 0; wn < STREAM_WORDS; wn++)
                    acc += p;
            }
        }
        sum += acc;
    }
    return sum;
#else
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        uint32_t acc = 0;
        for (int i = 0; i < dim; i++) {
            for (int j = 0; j < dim; j++) {
                uint8_t w = fc_w(i, j, dim);
                uint8_t xv = fc_x(j + r, dim);
                for (int wn = 0; wn < STREAM_WORDS; wn++) {
                    uint32_t swv = SW_SCGEN((uint32_t)w + (uint32_t)(wn * 0x100),
                                            (unsigned)((i + j + r) % 8));
                    uint32_t sxv = SW_SCGEN((uint32_t)xv + (uint32_t)(wn * 0x100),
                                            (unsigned)((j + 4) % 8));
                    acc += SW_POPCOUNT(swv & sxv);
                }
            }
        }
        sum += acc;
    }
    return sum;
#endif
}

static uint32_t conv3x3_xsc(int ch, int repeat) {
#if XSC_BUILD
    uint32_t total = 0;
    for (int r = 0; r < repeat; r++) {
        for (int kh = 0; kh < 3; kh++) {
            for (int kw = 0; kw < 3; kw++) {
                for (int c = 0; c < ch; c++) {
                    uint8_t w = (uint8_t)((kh * 7 + kw * 5 + c * 11 + r) & 0xFF);
                    uint8_t xv = (uint8_t)((kh * 9 + kw * 13 + c * 3 + 40 + r) & 0xFF);
                    for (int wn = 0; wn < STREAM_WORDS; wn++) {
                        uint32_t swv = xsc_scgen((uint32_t)w + (uint32_t)(wn * 0x100),
                                                 (unsigned)((kh * 3 + kw) % 8));
                        uint32_t sxv = xsc_scgen((uint32_t)xv + (uint32_t)(wn * 0x100),
                                                 (unsigned)((c + 4) % 8));
                        total = xsc_scdot(swv, sxv);
                    }
                }
            }
        }
    }
    return total;
#elif defined(BASELINE_DET)
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        uint32_t total = 0;
        for (int kh = 0; kh < 3; kh++) {
            for (int kw = 0; kw < 3; kw++) {
                for (int c = 0; c < ch; c++) {
                    uint8_t w = (uint8_t)((kh * 7 + kw * 5 + c * 11 + r) & 0xFF);
                    uint8_t xv = (uint8_t)((kh * 9 + kw * 13 + c * 3 + 40 + r) & 0xFF);
                    uint32_t p = (uint32_t)w * (uint32_t)xv;
                    for (int wn = 0; wn < STREAM_WORDS; wn++)
                        total += p;
                }
            }
        }
        sum += total;
    }
    return sum;
#else
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        uint32_t total = 0;
        for (int kh = 0; kh < 3; kh++) {
            for (int kw = 0; kw < 3; kw++) {
                for (int c = 0; c < ch; c++) {
                    uint8_t w = (uint8_t)((kh * 7 + kw * 5 + c * 11 + r) & 0xFF);
                    uint8_t xv = (uint8_t)((kh * 9 + kw * 13 + c * 3 + 40 + r) & 0xFF);
                    for (int wn = 0; wn < STREAM_WORDS; wn++) {
                        uint32_t swv = SW_SCGEN((uint32_t)w + (uint32_t)(wn * 0x100),
                                                (unsigned)((kh * 3 + kw) % 8));
                        uint32_t sxv = SW_SCGEN((uint32_t)xv + (uint32_t)(wn * 0x100),
                                                (unsigned)((c + 4) % 8));
                        total += SW_POPCOUNT(swv & sxv);
                    }
                }
            }
        }
        sum += total;
    }
    return sum;
#endif
}

static uint32_t cnn_mac_chain_xsc(int repeat) {
#if XSC_BUILD
    uint32_t acc = 0;
    for (int r = 0; r < repeat; r++) {
        (void)conv3x3_xsc(8, 1);
        for (int w = 0; w < STREAM_WORDS; w++) {
            uint32_t sa = xsc_scgen(0xA500u + (uint32_t)r * 0x2000u + (uint32_t)(w * 0x100), 3u);
            uint32_t sb = xsc_scgen(0x5A00u + (uint32_t)r * 0x2000u + (uint32_t)(w * 0x100), 5u);
            acc = xsc_scdot(sa, sb);
        }
    }
    return acc;
#else
    uint32_t s = 0;
    for (int r = 0; r < repeat; r++)
        s += conv3x3_xsc(8, 1) + dot_stochastic_xsc(0xA500u + (uint32_t)r * 0x2000u,
                                                      0x5A00u + (uint32_t)r * 0x2000u, 3u, 5u);
    return s;
#endif
}

static uint32_t tiny_mlp_xsc(int repeat) {
#if XSC_BUILD
    uint32_t acc = 0;
    for (int r = 0; r < repeat; r++) {
        for (int h = 0; h < 8; h++) {
            for (int i = 0; i < 8; i++) {
                uint8_t w = (uint8_t)((h + i * 7 + r) & 0xFF);
                uint8_t x = (uint8_t)((20 + i * 17 + r) & 0xFF);
                for (int wn = 0; wn < STREAM_WORDS; wn++) {
                    uint32_t swv = xsc_scgen((uint32_t)w + (uint32_t)(wn * 0x100),
                                             (unsigned)(h % 8));
                    uint32_t sxv = xsc_scgen((uint32_t)x + (uint32_t)(wn * 0x100),
                                             (unsigned)(i % 8));
                    acc = xsc_scdot(swv, sxv);
                }
            }
        }
        for (int o = 0; o < 4; o++) {
            for (int h = 0; h < 8; h++) {
                uint8_t w = (uint8_t)((o * 11 + h * 13 + r) & 0xFF);
                uint8_t x = (uint8_t)((30 + h * 19 + r) & 0xFF);
                for (int wn = 0; wn < STREAM_WORDS; wn++) {
                    uint32_t swv = xsc_scgen((uint32_t)w + (uint32_t)(wn * 0x100),
                                             (unsigned)(o % 8));
                    uint32_t sxv = xsc_scgen((uint32_t)x + (uint32_t)(wn * 0x100),
                                             (unsigned)(h % 8));
                    acc = xsc_scdot(swv, sxv);
                }
            }
        }
    }
    return acc;
#elif defined(BASELINE_DET)
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        uint32_t a = 0, b = 0;
        for (int h = 0; h < 8; h++) {
            for (int i = 0; i < 8; i++) {
                uint8_t w = (uint8_t)((h + i * 7 + r) & 0xFF);
                uint8_t x = (uint8_t)((20 + i * 17 + r) & 0xFF);
                uint32_t p = (uint32_t)w * (uint32_t)x;
                for (int wn = 0; wn < STREAM_WORDS; wn++)
                    a += p;
            }
        }
        for (int o = 0; o < 4; o++) {
            for (int h = 0; h < 8; h++) {
                uint8_t w = (uint8_t)((o * 11 + h * 13 + r) & 0xFF);
                uint8_t x = (uint8_t)((30 + h * 19 + r) & 0xFF);
                uint32_t p = (uint32_t)w * (uint32_t)x;
                for (int wn = 0; wn < STREAM_WORDS; wn++)
                    b += p;
            }
        }
        sum += a + b;
    }
    return sum;
#else
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        uint32_t a = 0, b = 0;
        for (int h = 0; h < 8; h++) {
            for (int i = 0; i < 8; i++) {
                uint8_t w = (uint8_t)((h + i * 7 + r) & 0xFF);
                uint8_t x = (uint8_t)((20 + i * 17 + r) & 0xFF);
                for (int wn = 0; wn < STREAM_WORDS; wn++) {
                    uint32_t swv = SW_SCGEN((uint32_t)w + (uint32_t)(wn * 0x100),
                                            (unsigned)(h % 8));
                    uint32_t sxv = SW_SCGEN((uint32_t)x + (uint32_t)(wn * 0x100),
                                            (unsigned)(i % 8));
                    a += SW_POPCOUNT(swv & sxv);
                }
            }
        }
        for (int o = 0; o < 4; o++) {
            for (int h = 0; h < 8; h++) {
                uint8_t w = (uint8_t)((o * 11 + h * 13 + r) & 0xFF);
                uint8_t x = (uint8_t)((30 + h * 19 + r) & 0xFF);
                for (int wn = 0; wn < STREAM_WORDS; wn++) {
                    uint32_t swv = SW_SCGEN((uint32_t)w + (uint32_t)(wn * 0x100),
                                            (unsigned)(o % 8));
                    uint32_t sxv = SW_SCGEN((uint32_t)x + (uint32_t)(wn * 0x100),
                                            (unsigned)(h % 8));
                    b += SW_POPCOUNT(swv & sxv);
                }
            }
        }
        sum += a + b;
    }
    return sum;
#endif
}

static uint32_t tiny_cnn_xsc(int repeat) {
#if XSC_BUILD
    uint32_t acc = 0;
    for (int r = 0; r < repeat; r++) {
        (void)conv3x3_xsc(4, 1);
        for (int i = 0; i < 4; i++) {
            for (int j = 0; j < 4; j++) {
                uint8_t w = (uint8_t)((i * 5 + j * 9 + r) & 0xFF);
                uint8_t x = (uint8_t)((50 + i + j * 7 + r) & 0xFF);
                for (int wn = 0; wn < STREAM_WORDS; wn++) {
                    uint32_t swv = xsc_scgen((uint32_t)w + (uint32_t)(wn * 0x100),
                                             (unsigned)(i % 8));
                    uint32_t sxv = xsc_scgen((uint32_t)x + (uint32_t)(wn * 0x100),
                                             (unsigned)(j % 8));
                    acc = xsc_scdot(swv, sxv);
                }
            }
        }
    }
    return acc;
#elif defined(BASELINE_DET)
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        sum += conv3x3_xsc(4, 1);
        uint32_t f = 0;
        for (int i = 0; i < 4; i++) {
            for (int j = 0; j < 4; j++) {
                uint8_t w = (uint8_t)((i * 5 + j * 9 + r) & 0xFF);
                uint8_t x = (uint8_t)((50 + i + j * 7 + r) & 0xFF);
                uint32_t p = (uint32_t)w * (uint32_t)x;
                for (int wn = 0; wn < STREAM_WORDS; wn++)
                    f += p;
            }
        }
        sum += f;
    }
    return sum;
#else
    uint32_t sum = 0;
    for (int r = 0; r < repeat; r++) {
        sum += conv3x3_xsc(4, 1);
        uint32_t f = 0;
        for (int i = 0; i < 4; i++) {
            for (int j = 0; j < 4; j++) {
                uint8_t w = (uint8_t)((i * 5 + j * 9 + r) & 0xFF);
                uint8_t x = (uint8_t)((50 + i + j * 7 + r) & 0xFF);
                for (int wn = 0; wn < STREAM_WORDS; wn++) {
                    uint32_t swv = SW_SCGEN((uint32_t)w + (uint32_t)(wn * 0x100),
                                            (unsigned)(i % 8));
                    uint32_t sxv = SW_SCGEN((uint32_t)x + (uint32_t)(wn * 0x100),
                                            (unsigned)(j % 8));
                    f += SW_POPCOUNT(swv & sxv);
                }
            }
        }
        sum += f;
    }
    return sum;
#endif
}

/* -------------------------------------------------------------------------- */
static uint32_t run_case(int id) {
    uint32_t r = 0;
    int rep = OUTER_REPEAT;

    switch (id) {
    case B_MICRO_SCGEN:
        for (int q = 0; q < rep * 64; q++) {
#if XSC_BUILD
            r ^= xsc_scgen((uint32_t)(0xACE0u + q), (uint32_t)(q & 7));
#else
            r ^= SW_SCGEN((uint32_t)(0xACE0u + q), (uint32_t)(q & 7));
#endif
        }
        break;
    case B_MICRO_SCDOT: {
        uint32_t a = 0xAAAAAAAAu, b = 0x55555555u;
        for (int q = 0; q < rep * 128; q++) {
#if XSC_BUILD
            r = xsc_scdot(a ^ (uint32_t)q, b ^ (uint32_t)(q << 1));
#else
            r += SW_POPCOUNT((a ^ (uint32_t)q) & (b ^ (uint32_t)(q << 1)));
#endif
        }
        break;
    }
    case B_MICRO_SCACC:
        for (int q = 0; q < rep * 128; q++) {
#if XSC_BUILD
            r = xsc_scacc(0xF0F0F0F0u ^ (uint32_t)q);
#else
            r += SW_POPCOUNT(0xF0F0F0F0u ^ (uint32_t)q);
#endif
        }
        break;
    case B_MICRO_SCRD_POLL_1:
    case B_MICRO_SCRD_POLL_2:
    case B_MICRO_SCRD_POLL_4:
    case B_MICRO_SCRD_POLL_8:
    case B_MICRO_SCRD_POLL_16: {
        int poll = 1 << (id - B_MICRO_SCRD_POLL_1);
        for (int q = 0; q < rep * 8; q++) {
            for (int k = 0; k < poll; k++) {
#if XSC_BUILD
                r = xsc_scdot((uint32_t)q, (uint32_t)(q * 7));
#else
                r += SW_POPCOUNT((uint32_t)q & (uint32_t)(q * 7));
#endif
            }
#if XSC_BUILD
            r ^= xsc_scrd();
#endif
        }
        break;
    }
    case B_DOT_16:
        r = dot_len_xsc(16, 0x3000u, rep);
        break;
    case B_DOT_64:
        r = dot_len_xsc(64, 0x4000u, rep);
        break;
    case B_DOT_256:
        r = dot_len_xsc(256, 0x5000u, rep);
        break;
    case B_DOT_1024:
        r = dot_len_xsc(1024, 0x6000u, rep);
        break;
    case B_FIR_8:
        r = fir_ntaps_xsc(8, rep);
        break;
    case B_FIR_16:
        r = fir_ntaps_xsc(16, rep);
        break;
    case B_FIR_32:
        r = fir_ntaps_xsc(32, rep);
        break;
    case B_SIGMOID:
#if XSC_BUILD
        for (int q = 0; q < rep; q++) {
            for (unsigned x = 0; x < 256u; x += 51u)
                r = sigmoid_one_xsc((uint8_t)(x + (unsigned)q));
        }
#else
        r = 0;
        for (int q = 0; q < rep; q++) {
            for (unsigned x = 0; x < 256u; x += 51u)
                r += sigmoid_one_xsc((uint8_t)(x + (unsigned)q));
        }
#endif
        break;
    case B_MATVEC_16:
        r = matvec16_xsc(rep);
        break;
    case B_FC_64:
        r = fc_layer_xsc(64, rep / 2 > 0 ? rep / 2 : 1);
        break;
    case B_FC_128:
        r = fc_layer_xsc(128, rep / 4 > 0 ? rep / 4 : 1);
        break;
    case B_CONV_3x3_8:
        r = conv3x3_xsc(8, rep);
        break;
    case B_CONV_3x3_16:
        r = conv3x3_xsc(16, rep / 2 > 0 ? rep / 2 : 1);
        break;
    case B_CNN_MAC_CHAIN:
        r = cnn_mac_chain_xsc(rep);
        break;
    case B_TINY_MLP:
        r = tiny_mlp_xsc(rep);
        break;
    case B_TINY_CNN:
        r = tiny_cnn_xsc(rep);
        break;
    default:
        r = 0xDEADBEEFu;
        break;
    }
#if XSC_BUILD
    if (id != B_MICRO_SCGEN && id != B_MICRO_SCACC)
        r ^= xsc_scrd();
#endif
    return r;
}

int main(void) {
    volatile uint32_t out = run_case(BENCH_ID);
    printf("bench_id=%d out=%u\n", BENCH_ID, (unsigned)out);
    return 0;
}
