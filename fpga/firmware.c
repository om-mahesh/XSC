#include <stdint.h>

#define UART_ADDR ((volatile uint32_t*)0x10000000)

void uart_putc(char c) {
    *UART_ADDR = c;
    // Wait for UART to finish (simple delay)
    for (volatile int i = 0; i < 500; i++);
}

void uart_puts(const char* s) {
    while (*s) uart_putc(*s++);
}

void uart_puthex(uint32_t v) {
    char buf[9]; buf[8] = 0;
    for (int i = 7; i >= 0; i--) {
        int n = v & 0xF;
        buf[i] = n < 10 ? '0'+n : 'A'+n-10;
        v >>= 4;
    }
    uart_puts(buf);
}

// XSC instruction macros
#define SCGEN(rd,rs1,rs2) \
    __asm__ volatile(".insn r 0x0B,0,0,%0,%1,%2" : "=r"(rd) : "r"(rs1),"r"(rs2))
#define SCDOT(rd,rs1,rs2) \
    __asm__ volatile(".insn r 0x2B,1,0,%0,%1,%2" : "=r"(rd) : "r"(rs1),"r"(rs2))
#define SCACC(rd,rs1) \
    __asm__ volatile(".insn r 0x0B,1,0,%0,%1,x0" : "=r"(rd) : "r"(rs1))
#define SCRD(rd) \
    __asm__ volatile(".insn r 0x0B,2,0,%0,x0,x0" : "=r"(rd))
#define SCWT(rs1) \
    __asm__ volatile(".insn r 0x0B,3,0,x0,%0,x0" :: "r"(rs1))

void run_tests(void) {
    uint32_t result, scc;

    // Test 1: SCGEN produces non-zero output
    uart_puts("T1:SCGEN:");
    SCGEN(result, 0xDEAD, 0);
    uart_puthex(result);
    uart_puts(result != 0 ? ":PASS\r\n" : ":FAIL\r\n");

    // Test 2: SCDOT all-ones = 32
    uart_puts("T2:SCDOT:");
    SCDOT(result, 0xFFFFFFFF, 0xFFFFFFFF);
    uart_puthex(result);
    uart_puts(result == 32 ? ":PASS\r\n" : ":FAIL\r\n");

    // Test 3: SCACC popcount(0xF0F0F0F0) = 16
    uart_puts("T3:SCACC:");
    SCACC(result, 0xF0F0F0F0);
    uart_puthex(result);
    uart_puts(result == 16 ? ":PASS\r\n" : ":FAIL\r\n");

    // Test 4: SCRD readable
    uart_puts("T4:SCRD:");
    SCRD(scc);
    uart_puthex(scc);
    uart_puts(":OK\r\n");

    // Test 5: 8x SCDOT accumulation = 128
    uart_puts("T5:ACC8x:");
    uint32_t acc = 0;
    for (int i = 0; i < 8; i++)
        SCDOT(acc, 0xAAAAAAAA, 0xAAAAAAAA);
    uart_puthex(acc);
    uart_puts(acc == 128 ? ":PASS\r\n" : ":FAIL\r\n");

    // Test 6: SCWT threshold write
    uart_puts("T6:SCWT:");
    SCWT(0x0800);
    SCRD(scc);
    uart_puthex(scc);
    uart_puts(":OK\r\n");

    uart_puts("DONE\r\n");
}

void main(void) {
    uart_puts("\r\nXSC v2 Hardware Test\r\n");
    uart_puts("====================\r\n");
    run_tests();
    while(1);
}
