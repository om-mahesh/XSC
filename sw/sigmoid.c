/*
 * XSC Benchmark: Stochastic Sigmoid Approximation
 * Degree-4 Bernstein polynomial: σ(x) ≈ B4(x) = Σ C(4,k) * x^k * (1-x)^(4-k) * σ(k/4)
 *
 * Compile: riscv32-unknown-elf-gcc -march=rv32i -mabi=ilp32 -Os
 *          -o sigmoid_xsc.elf sigmoid.c
 */

#include "xsc_intrinsics.h"

// Bernstein coefficients for sigmoid approximation
// σ(0/4)=0.500, σ(1/4)=0.562, σ(2/4)=0.622, σ(3/4)=0.679, σ(4/4)=0.731
// Scaled to 8-bit (×256): 128, 144, 159, 174, 187
static const unsigned char bernstein_sigma[5] = {128, 144, 159, 174, 187};

// Binomial coefficients C(4,k): 1, 4, 6, 4, 1
static const unsigned char binom4[5] = {1, 4, 6, 4, 1};

// Stochastic sigmoid computation
// Input x is 8-bit (0-255, representing 0.0 to 1.0)
unsigned int sigmoid_xsc(unsigned char x) {
    unsigned int result_acc = 0;

    for (int k = 0; k < 5; k++) {
        // For each Bernstein basis term:
        //   term = C(4,k) * x^k * (1-x)^(4-k) * σ(k/4)
        //
        // In SC: x^k = AND of k independent copies of x-stream
        //         (1-x)^(4-k) = AND of (4-k) copies of NOT(x)-stream
        //         multiply by σ(k/4) via another AND

        unsigned int term_acc = 0;

        for (int chunk = 0; chunk < 4; chunk++) {  // 128-bit streams
            // Generate x-stream
            unsigned int sx = xsc_scgen((unsigned int)x + chunk * 0x100, chunk % 8);
            // Generate coefficient stream
            unsigned int sc = xsc_scgen(
                (unsigned int)(bernstein_sigma[k]) + chunk * 0x100,
                (chunk + 3) % 8
            );

            // Multiply: AND gate
            unsigned int product = xsc_scdot(sx, sc);
            term_acc += product;
        }

        // Scale by binomial coefficient (done in binary domain)
        result_acc += term_acc * binom4[k];
    }

    return result_acc;
}

// Software reference sigmoid (fixed-point, 8-bit precision)
unsigned int sigmoid_reference(unsigned char x) {
    // Simple lookup table approximation
    // σ(x/256) * 256
    int xint = (int)x - 128;  // Center around 0
    // Piecewise linear approximation
    if (xint < -64) return 32;           // ~0.125
    else if (xint < 0) return 128 + xint; // Linear ramp
    else if (xint < 64) return 128 + xint; // Linear ramp
    else return 224;                      // ~0.875
}

void sys_exit(int code) {
    register int a0 asm("a0") = code;
    register int a7 asm("a7") = 93;
    asm volatile ("ecall" : : "r"(a0), "r"(a7));
}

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
    // Test sigmoid at several points
    unsigned char test_points[] = {0, 64, 128, 192, 255};
    for (int i = 0; i < 5; i++) {
        unsigned int ref = sigmoid_reference(test_points[i]);
        print_str("x="); print_dec(test_points[i]);
        print_str(" ref="); print_dec(ref);
#ifndef BASELINE
        unsigned int xsc = sigmoid_xsc(test_points[i]);
        print_str(" xsc="); print_dec(xsc);
#endif
        print_str("\r\n");
    }
    sys_exit(0);
}

void _start(void) __attribute__((section(".text.start")));
void _start(void) {
    asm volatile ("lui sp, %hi(0x00010000)");
    asm volatile ("addi sp, sp, %lo(0x00010000)");
    main();
}
