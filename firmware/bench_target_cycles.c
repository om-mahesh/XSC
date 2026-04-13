/*
 * Target-aligned cycle study firmware for picorv32_xsc_top counters.
 * Writes plain-text lines to UART MMIO (0x1000_0000).
 */
#include <stdint.h>

#define MMIO_UART        0x10000000u
#define MMIO_CTR_CYCLES  0x20000000u
#define MMIO_CTR_COMMITS 0x20000004u
#define MMIO_CTR_SCGEN   0x20000008u
#define MMIO_CTR_SCDOT   0x2000000Cu
#define MMIO_CTR_SCRD    0x20000010u
#define MMIO_CTR_SCWT    0x20000014u
#define MMIO_CTR_WAIT    0x20000018u
#define MMIO_CTR_HCYC    0x2000001Cu
#define MMIO_CTR_CLR     0x20000020u

#define OPC_C0 0x0Bu
#define OPC_C1 0x2Bu

static inline uint32_t rd32(uint32_t a) { return *(volatile uint32_t *)a; }
static inline void wr32(uint32_t a, uint32_t v) { *(volatile uint32_t *)a = v; }
static inline void putc_uart(char c) { wr32(MMIO_UART, (uint32_t)(uint8_t)c); }

static void puts_uart(const char *s) {
  while (*s) putc_uart(*s++);
}

static void puthex32(uint32_t x) {
  const char *hex = "0123456789ABCDEF";
  for (int i = 7; i >= 0; --i) putc_uart(hex[(x >> (i * 4)) & 0xFu]);
}

static void putdec(uint32_t v) {
  char buf[16];
  int n = 0;
  if (v == 0) {
    putc_uart('0');
    return;
  }
  while (v > 0 && n < 16) {
    buf[n++] = (char)('0' + (v % 10u));
    v /= 10u;
  }
  for (int i = n - 1; i >= 0; --i) putc_uart(buf[i]);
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

static inline uint32_t xsc_scrd(void) {
  uint32_t rd;
  __asm__ volatile(".insn r %c[opc], 2, 0, %[rd], zero, zero"
                   : [rd] "=r"(rd)
                   : [opc] "i"(OPC_C0));
  return rd;
}

static void report(const char *tag, uint32_t outv) {
  puts_uart("K=");
  puts_uart(tag);
  puts_uart(" OUT=0x");
  puthex32(outv);
  puts_uart(" CYC=");
  putdec(rd32(MMIO_CTR_CYCLES));
  puts_uart(" CM=");
  putdec(rd32(MMIO_CTR_COMMITS));
  puts_uart(" SCGEN=");
  putdec(rd32(MMIO_CTR_SCGEN));
  puts_uart(" SCDOT=");
  putdec(rd32(MMIO_CTR_SCDOT));
  puts_uart(" SCRD=");
  putdec(rd32(MMIO_CTR_SCRD));
  puts_uart(" WAIT=");
  putdec(rd32(MMIO_CTR_WAIT));
  puts_uart(" HCYC=");
  putdec(rd32(MMIO_CTR_HCYC));
  puts_uart("\n");
}

static uint32_t run_fir16_like(void) {
  uint32_t acc = 0;
  for (int t = 0; t < 16; ++t) {
    uint32_t a = xsc_scgen((uint32_t)(0x100u + t * 13u), (uint32_t)(t & 7));
    uint32_t b = xsc_scgen((uint32_t)(0x180u + t * 17u), (uint32_t)((t + 3) & 7));
    acc = xsc_scdot(a, b);
  }
  return acc ^ xsc_scrd();
}

static uint32_t run_cnn_chain_like(void) {
  uint32_t acc = 0;
  for (int i = 0; i < 128; ++i) {
    uint32_t a = xsc_scgen((uint32_t)(0x220u + i), (uint32_t)(i & 7));
    uint32_t b = xsc_scgen((uint32_t)(0x440u + i), (uint32_t)((i + 5) & 7));
    acc = xsc_scdot(a, b);
    if ((i & 3) == 0) acc ^= xsc_scrd();
  }
  return acc;
}

int main(void) {
  puts_uart("XSC_TARGET_CYCLE_BENCH_BEGIN\n");

  wr32(MMIO_CTR_CLR, 1u);
  report("warmup", xsc_scrd());

  wr32(MMIO_CTR_CLR, 1u);
  report("fir16_like", run_fir16_like());

  wr32(MMIO_CTR_CLR, 1u);
  report("cnn_chain_like", run_cnn_chain_like());

  puts_uart("XSC_TARGET_CYCLE_BENCH_END\n");
  while (1) {
  }
  return 0;
}
