/*
 * XSC gem5 Benchmark: 3×3×8 CNN MAC Kernel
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

#define KH 3
#define KW 3
#define CH 8
#define CHUNKS 8  /* 256-bit = 8×32 */

static const uint8_t weights[KH][KW][CH] = {
  {{32,64,16,48,80,112,144,176},{48,96,32,64,96,128,160,192},{32,64,16,48,80,112,144,176}},
  {{64,128,48,96,128,160,192,224},{128,192,96,160,192,224,240,248},{64,128,48,96,128,160,192,224}},
  {{32,64,16,48,80,112,144,176},{48,96,32,64,96,128,160,192},{32,64,16,48,80,112,144,176}}
};
static const uint8_t input_patch[KH][KW][CH] = {
  {{100,150,120,200,80,160,140,100},{120,180,140,220,100,180,160,120},{110,160,130,210,90,170,150,110}},
  {{130,190,150,230,110,190,170,130},{200,240,180,250,150,220,200,180},{140,200,160,240,120,200,180,140}},
  {{90,140,110,190,70,150,130,90},{100,150,120,200,80,160,140,100},{95,145,115,195,75,155,135,95}}
};

static uint32_t cnn_mac_reference(void) {
    uint32_t acc = 0;
    for (int kh = 0; kh < KH; kh++)
        for (int kw = 0; kw < KW; kw++)
            for (int ch = 0; ch < CH; ch++)
                acc += (uint32_t)weights[kh][kw][ch] * (uint32_t)input_patch[kh][kw][ch];
    return acc;
}

static uint32_t cnn_mac_baseline_sw(void) {
    uint32_t total = 0;
    for (int kh = 0; kh < KH; kh++)
      for (int kw = 0; kw < KW; kw++)
        for (int ch = 0; ch < CH; ch++) {
            uint8_t w = weights[kh][kw][ch], x = input_patch[kh][kw][ch];
            for (int c = 0; c < CHUNKS; c++) {
                uint32_t sw = sw_scgen((uint32_t)w + c*0x100, (uint32_t)((kh*3+kw)%8));
                uint32_t sx = sw_scgen((uint32_t)x + c*0x100, (uint32_t)((ch+4)%8));
                total += sw_popcount(sw & sx);
            }
        }
    return total;
}

/* Same nests as SW-SC; inner step = uint8 MAC (deterministic DSP baseline). */
static uint32_t cnn_mac_baseline_det_mac(void) {
    uint32_t total = 0;
    for (int kh = 0; kh < KH; kh++)
      for (int kw = 0; kw < KW; kw++)
        for (int ch = 0; ch < CH; ch++) {
            const uint32_t p =
                (uint32_t)weights[kh][kw][ch] * (uint32_t)input_patch[kh][kw][ch];
#if defined(BASELINE_DET_VEC)
#pragma GCC unroll 8
#endif
            for (int c = 0; c < CHUNKS; c++)
                total += p;
        }
    return total;
}

#ifndef BASELINE
static uint32_t cnn_mac_xsc(void) {
    uint32_t total = 0;
    for (int kh = 0; kh < KH; kh++)
      for (int kw = 0; kw < KW; kw++)
        for (int ch = 0; ch < CH; ch++) {
            uint8_t w = weights[kh][kw][ch], x = input_patch[kh][kw][ch];
            for (int c = 0; c < CHUNKS; c++) {
                uint32_t sw = xsc_scgen((uint32_t)w + c*0x100, (uint32_t)((kh*3+kw)%8));
                uint32_t sx = xsc_scgen((uint32_t)x + c*0x100, (uint32_t)((ch+4)%8));
                total = xsc_scdot(sw, sx);
            }
        }
    return total;
}
#endif

int main(void) {
    uint32_t ref = cnn_mac_reference();
    printf("CNN-MAC Reference (binary): %u\n", ref);
#if defined(BASELINE_DET) || defined(BASELINE_DET_VEC)
    uint32_t d = cnn_mac_baseline_det_mac();
    printf("CNN-MAC Baseline (det-MAC): %u\n", d);
#elif defined(BASELINE)
    uint32_t sw = cnn_mac_baseline_sw();
    printf("CNN-MAC Baseline (SW-SC):   %u\n", sw);
#else
    uint32_t xsc = cnn_mac_xsc();
    uint32_t scc = xsc_scrd();
    printf("CNN-MAC XSC result:         %u\n", xsc);
    printf("CNN-MAC SCC estimate:       %u\n", scc);
    printf("Total SCDOT ops: %d\n", KH * KW * CH * CHUNKS);
#endif
    return 0;
}
