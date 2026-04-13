#include <stdint.h>
#include <stdbool.h>

// Zynq-7000 PS UART1 (Onboard USB-UART for Zybo Z7)
#define UART_BASE     0xE0001000
#define UART_CONTROL  *((volatile uint32_t*)(UART_BASE + 0x00))
#define UART_STATUS   *((volatile uint32_t*)(UART_BASE + 0x2C))
#define UART_TX_FIFO  *((volatile uint32_t*)(UART_BASE + 0x30))

// Channel Status Register Bits
#define UART_STATUS_TXFULL  (1 << 4)

void uart_init() {
    // DO NOT override UART_CONTROL! 
    // ps7_init.tcl (from Vivado) already perfectly configures the baud rate, 
    // UART clock, and TX/RX bits for 115200 8N1.
    // Overriding it with 0x14 resets the receiver and breaks the config.
}

void putchar(char c) {
    while (UART_STATUS & UART_STATUS_TXFULL);
    UART_TX_FIFO = c;
}

void print(const char *s) {
    while (*s) putchar(*s++);
}

void _start() {
    uart_init();

    // 1-second delay loop (PicoRV32 at 100MHz) 
    // This allows ps7_init from XSCT to completely finish and 
    // user to connect PuTTY before we blast characters!
    for (volatile int i = 0; i < 10000000; i++);

    // Minimal Smoke Test Loop
    while (1) {
        print("HELLO XSC\r\n");
        // Simple delay loop between prints
        for (volatile int i = 0; i < 5000000; i++);
    }
}
