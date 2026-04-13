/*
 * PS HIL bridge: UART command front-end to xsc_hil_csr_axil in PL.
 * Define HIL_BASE from Vivado/Vitis xparameters.h (S_AXI_HIL segment).
 */
#include "hil_regs.h"
#include "sleep.h"
#include "xil_io.h"
#include "xil_printf.h"
#include "xil_types.h"
#include "xparameters.h"
#include "xuartps.h"

#if defined(XPAR_XSC_PS_PL_0_S_AXI_HIL_BASEADDR)
#  define HIL_BASE XPAR_XSC_PS_PL_0_S_AXI_HIL_BASEADDR
#elif defined(XPAR_XSC_PS_PL_S_AXI_HIL_BASEADDR)
#  define HIL_BASE XPAR_XSC_PS_PL_S_AXI_HIL_BASEADDR
#else
#  define HIL_BASE 0x43C00000U
#  warning HIL_BASE fallback — set from xparameters.h after export
#endif

#if defined(XPAR_XUARTPS_1_DEVICE_ID)
#  define UART_CFG_ID XPAR_XUARTPS_1_DEVICE_ID
#elif defined(XPAR_XUARTPS_0_DEVICE_ID)
#  define UART_CFG_ID XPAR_XUARTPS_0_DEVICE_ID
#else
#  error UART instance not found
#endif

static XUartPs Uart;

static void mmio_wr(u32 o, u32 v) {
  Xil_Out32((UINTPTR)(HIL_BASE + o), v);
}

static u32 mmio_rd(u32 o) {
  return Xil_In32((UINTPTR)(HIL_BASE + o));
}

static void uart_put_s(const char *s) {
  xil_printf("%s", s);
}

static void uart_put_hex_u32(u32 v) {
  int i;
  for (i = 7; i >= 0; i--) {
    u32 d = (v >> (i * 4)) & 0xFu;
    char c = (char)(d < 10 ? ('0' + d) : ('a' + (d - 10)));
    xil_printf("%c", c);
  }
}

static void print_test_line(int n, int pass, u32 val) {
  xil_printf("TEST_%d:%s:", n, pass ? "PASS" : "FAIL");
  uart_put_hex_u32(val);
  xil_printf("\r\n");
}

static int wait_done(u32 timeout_us) {
  u32 t = 0;
  while (t < timeout_us) {
    u32 st = mmio_rd(HIL_OFF_STATUS);
    if (st & STAT_DONE)
      return 1;
    usleep(1000);
    t += 1000;
  }
  return 0;
}

static void clear_start_and_done(void) {
  mmio_wr(HIL_OFF_CTRL, CTRL_CLR_DONE);
  usleep(50);
  mmio_wr(HIL_OFF_CTRL, 0);
}

static int run_one_hw_test(int n, u32 timeout_us) {
  clear_start_and_done();
  mmio_wr(HIL_OFF_TEST_SEL, (u32)n);
  mmio_wr(HIL_OFF_CTRL, CTRL_START);
  if (!wait_done(timeout_us)) {
    mmio_wr(HIL_OFF_CTRL, 0);
    print_test_line(n, 0, 0xFFFFFFFFu);
    return 0;
  }
  u32 st = mmio_rd(HIL_OFF_STATUS);
  u32 r0 = mmio_rd(HIL_OFF_RESULT0);
  int pass = (st & STAT_PASS) && !(st & STAT_FAIL);
  print_test_line(n, pass, r0);
  mmio_wr(HIL_OFF_CTRL, 0);
  while ((mmio_rd(HIL_OFF_CTRL) & CTRL_START) != 0) {
    mmio_wr(HIL_OFF_CTRL, 0);
    usleep(100);
  }
  return pass;
}

static void cmd_ping(void) {
  xil_printf("PONG\r\n");
}

static void cmd_status(void) {
  u32 st = mmio_rd(HIL_OFF_STATUS);
  u32 id = mmio_rd(HIL_OFF_TEST_ID);
  xil_printf("STATUS=0x");
  uart_put_hex_u32(st);
  xil_printf(" TEST_ID=%lu\r\n", (unsigned long)id);
}

static void cmd_help(void) {
  xil_printf("Commands: HELP PING STATUS RUN 1..5 RUNALL\r\n");
}

static int is_run_all(const char *line) {
  return line[0] == 'R' && line[1] == 'U' && line[2] == 'N' && line[3] == 'A' &&
         line[4] == 'L' && line[5] == 'L' &&
         (line[6] == '\0' || line[6] == '\r' || line[6] == '\n');
}

static int try_line(const char *line) {
  int i;
  if (line[0] == 'R' && line[1] == 'U' && line[2] == 'N' && line[3] == ' ') {
    int n = line[4] - '0';
    if (n >= 1 && n <= 5 &&
        (line[5] == '\0' || line[5] == '\r' || line[5] == '\n')) {
      (void)run_one_hw_test(n, 30U * 1000000U);
      return 0;
    }
    return 1;
  }
  if (is_run_all(line)) {
    int ok = 1;
    for (i = 1; i <= 5; i++) {
      if (!run_one_hw_test(i, 30U * 1000000U))
        ok = 0;
    }
    return ok ? 0 : 1;
  }
  return -1;
}

int main(void) {
  XUartPs_Config *ucfg = XUartPs_LookupConfig(UART_CFG_ID);
  XUartPs_CfgInitialize(&Uart, ucfg, ucfg->BaseAddr);
  XUartPs_SetBaudRate(&Uart, 115200U);

  xil_printf("\r\nps_bridge: HIL @ 0x%08X\r\n", HIL_BASE);
  cmd_help();

  char line[32];
  int li = 0;

  for (;;) {
    u8 ch;
    u32 sr = XUartPs_ReadReg(Uart.Config.BaseAddress, XUARTPS_SR_OFFSET);
    if ((sr & XUARTPS_SR_RXEMPTY) == XUARTPS_SR_RXEMPTY) {
      usleep(2000);
      continue;
    }
    ch = (u8)XUartPs_ReadReg(Uart.Config.BaseAddress, XUARTPS_FIFO_OFFSET);
    if (ch == '\r' || ch == '\n') {
      if (li > 0) {
        line[li] = '\0';
        li = 0;
        if (line[0] == 'H' || (line[0] == 'h' && line[1] == 'e'))
          cmd_help();
        else if ((line[0] == 'P' && line[1] == 'I') || (line[0] == 'p' && line[1] == 'i'))
          cmd_ping();
        else if ((line[0] == 'S' && line[1] == 'T') || (line[0] == 's' && line[1] == 't'))
          cmd_status();
        else if (try_line(line) < 0)
          xil_printf("?\r\n");
      }
      continue;
    }
    if (li < (int)sizeof(line) - 1)
      line[li++] = (char)ch;
  }
}
