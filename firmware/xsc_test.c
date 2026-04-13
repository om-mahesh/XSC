/*
 * XSC HIL firmware — PS-controlled via xsc_hil_csr_axil @ 0x0400_0000.
 * No host UART; PicoRV32 waits on CTRL.start, runs TEST_SEL, writes STATUS/RESULT*.
 */
#include "hil_reg_map.h"
#include <stdint.h>

#define OPC_C0 0x0Bu
#define OPC_C1 0x2Bu

static inline uint32_t rd32(uint32_t a) {
  return *(volatile uint32_t *)a;
}

static inline void wr32(uint32_t a, uint32_t v) {
  *(volatile uint32_t *)a = v;
}

static inline uint32_t xsc_acc_clear(void) {
  uint32_t rd;
  __asm__ volatile(".insn r %c[opc], 1, 0x7e, %[rd], zero, zero"
                   : [rd] "=r"(rd)
                   : [opc] "i"(OPC_C1));
  return rd;
}

static inline uint32_t xsc_scgen(uint32_t seed, uint32_t perm) {
  uint32_t rd;
  __asm__ volatile(".insn r %c[opc], 0, 0, %[rd], %[rs1], %[rs2]"
                   : [rd] "=r"(rd)
                   : [opc] "i"(OPC_C0), [rs1] "r"(seed), [rs2] "r"(perm));
  return rd;
}

static inline uint32_t xsc_scdot(uint32_t a, uint32_t b) {
  uint32_t rd;
  __asm__ volatile(".insn r %c[opc], 1, 0, %[rd], %[rs1], %[rs2]"
                   : [rd] "=r"(rd)
                   : [opc] "i"(OPC_C1), [rs1] "r"(a), [rs2] "r"(b));
  return rd;
}

static inline uint32_t xsc_scrd_scc(void) {
  uint32_t rd;
  __asm__ volatile(".insn r %c[opc], 2, 0, %[rd], zero, zero"
                   : [rd] "=r"(rd)
                   : [opc] "i"(OPC_C0));
  return rd;
}

static inline uint32_t xsc_scrd_thr(void) {
  uint32_t rd;
  __asm__ volatile(".insn r %c[opc], 2, 1, %[rd], zero, zero"
                   : [rd] "=r"(rd)
                   : [opc] "i"(OPC_C0));
  return rd;
}

static inline void xsc_scwt(uint32_t t) {
  uint32_t j;
  __asm__ volatile(".insn r %c[opc], 3, 0, %[rd], %[rs1], zero"
                   : [rd] "=&r"(j)
                   : [opc] "i"(OPC_C0), [rs1] "r"(t)
                   : "memory");
}

static void run_one(uint32_t sel) {
  uint32_t r0 = 0, r1 = 0, r2 = 0;
  int pass = 0;

  wr32(HIL_TEST_ID, sel);
  wr32(HIL_STATUS, STAT_BUSY);

  switch (sel) {
  case 1: { /* SCGEN */
    r0 = xsc_scgen(0xDEADu, 0u);
    pass = (r0 != 0u);
    break;
  }
  case 2: { /* 8× SCDOT */
    xsc_acc_clear();
    const uint32_t pat = 0xAAAAAAAAu;
    uint32_t acc = 0;
    for (int i = 0; i < 8; i++)
      acc = xsc_scdot(pat, pat);
    r0 = acc;
    pass = (acc == 128u);
    break;
  }
  case 3: { /* 8 identical streams, SCC + proxy high-corr flag */
    xsc_acc_clear();
    xsc_scwt(0x0400u);
    const uint32_t p = 0xF0F0F0F0u;
    for (int i = 0; i < 8; i++)
      xsc_scdot(p, p);
    uint32_t scc = xsc_scrd_scc() & 0xffffu;
    int hi = (int)(scc & 0x8000u ? (0x10000u - (scc & 0xffffu)) : scc);
    int hc = (hi > 2000);
    pass = hc;
    r0 = (scc & 0xffffu) | ((uint32_t)hc << 16);
    r1 = (uint32_t)hi;
    break;
  }
  case 4: { /* SCWT readback */
    xsc_scwt(0x1000u);
    uint32_t thr = xsc_scrd_thr() & 0xffffu;
    r0 = thr;
    pass = (thr == 0x1000u);
    break;
  }
  case 5: { /* 16-tap popcount / “FIR-style” dot chain */
    xsc_acc_clear();
    static const uint32_t k[16] = {0xFFFFFFFFu, 0xAAAAAAAAu, 0x55555555u, 0x33333333u,
                                    0xCCCCCCCCu, 0x0F0F0F0Fu, 0xF0F0F0F0u, 0x00FF00FFu,
                                    0xFF00FF00u, 0x12345678u, 0x87654321u, 0xDEADBEEFu,
                                    0xCAFEBABEu, 0x0FF1CEu, 0xFACEFEEDu, 0xBEEFCAFEu};
    uint32_t d = 0xAAAAAAAAu;
    uint32_t golden = 0;
    for (int i = 0; i < 16; i++) {
      uint32_t andv = k[i] & d;
      for (int b = 0; b < 32; b++)
        golden += (andv >> b) & 1u;
    }
    uint32_t hw = 0;
    for (int i = 0; i < 16; i++)
      hw = xsc_scdot(k[i], d);
    r0 = hw;
    r1 = golden;
    pass = (hw == golden);
    break;
  }
  default:
    pass = 0;
    r0 = 0xDEAD0000u | sel;
    break;
  }

  wr32(HIL_RESULT0, r0);
  wr32(HIL_RESULT1, r1);
  wr32(HIL_RESULT2, r2);
  uint32_t st = STAT_DONE;
  if (pass)
    st |= STAT_PASS;
  else
    st |= STAT_FAIL;
  if (sel == 3 && pass)
    st |= STAT_HC;
  wr32(HIL_STATUS, st);
}

int main(void) {
  for (;;) {
    while ((rd32(HIL_CTRL) & CTRL_START) == 0) {
    }
    uint32_t sel = rd32(HIL_TEST_SEL);
    run_one(sel);
    while ((rd32(HIL_CTRL) & CTRL_START) != 0) {
    }
  }
  return 0;
}
