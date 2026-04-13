/*
 * XSC Benchmark: 16-tap FIR Filter
 * Uses SCDOT for stochastic MAC with 256-bit streams
 *
 * Compile: riscv32-unknown-elf-gcc -march=rv32i -mabi=ilp32 -Os
 *          -o fir16_xsc.elf fir16.c
 */

#include "xsc_intrinsics.h"

// 16-tap FIR coefficients (8-bit unsigned, scaled to 0-255)
static const unsigned char coeffs[16] = {
    8, 16, 32, 64, 96, 128, 160, 192,
    192, 160, 128, 96, 64, 32, 16, 8
};

// Input samples (8-bit)
static const unsigned char input[16] = {
    100, 150, 200, 180, 160, 140, 120, 100,
    80, 60, 40, 60, 80, 100, 120, 140
};

// Software reference FIR (binary)
int fir_reference(void) {
    int acc = 0;
    for (int i = 0; i < 16; i++) {
        acc += (int)coeffs[i] * (int)input[i];
    }
    return acc;
}

// XSC stochastic FIR (256-bit streams = 8 x 32-bit chunks)
int fir_xsc(void) {
    unsigned int total_acc = 0;

    for (int tap = 0; tap < 16; tap++) {
        // Generate stochastic bitstreams for coefficient and input
        // P(bit=1) = value/256 — achieved by using seed = value
        for (int chunk = 0; chunk < 8; chunk++) {
            unsigned int stream_coeff = xsc_scgen(
                (unsigned int)coeffs[tap] + chunk * 0x100,
                (tap * 2) % 8         // Vary permutation per tap
            );
            unsigned int stream_input = xsc_scgen(
                (unsigned int)input[tap] + chunk * 0x100,
                (tap * 2 + 1) % 8     // Different permutation
            );

            // Correlation-aware dot product
            total_acc = xsc_scdot(stream_coeff, stream_input);
        }
    }

    return total_acc;
}

void sys_exit(int code) {
    register int a0 asm("a0") = code;
    register int a7 asm("a7") = 93;
    asm volatile ("ecall" : : "r"(a0), "r"(a7));
}

// Minimal UART output for standalone testing
#define UART_TX ((volatile char *)0x10000000)
void print_dec(int val) {
    if (val < 0) { *UART_TX = '-'; val = -val; }
    if (val == 0) { *UART_TX = '0'; return; }
    char buf[10]; int i = 0;
    while (val > 0) { buf[i++] = '0' + (val % 10); val /= 10; }
    while (--i >= 0) *UART_TX = buf[i];
}
void print_str(const char *s) { while(*s) *UART_TX = *s++; }

void main(void) {
    int ref = fir_reference();
    
    print_str("FIR-16 Reference: "); print_dec(ref); print_str("\r\n");

#ifndef BASELINE
    int xsc = fir_xsc();
    unsigned int scc = xsc_scrd();
    print_str("FIR-16 XSC:       "); print_dec(xsc); print_str("\r\n");
    print_str("Final SCC:        "); print_dec(scc); print_str("\r\n");
#endif

    sys_exit(0);
}

void _start(void) __attribute__((section(".text.start")));
void _start(void) {
    asm volatile ("lui sp, %hi(0x00010000)");
    asm volatile ("addi sp, sp, %lo(0x00010000)");
    main();
}
