/*
 * XSC Benchmark: 3x3x8 CNN MAC Kernel
 * Representative of first convolutional layer in LeNet-5
 * 72 SCDOT operations (3×3 spatial × 8 channels)
 *
 * Compile: riscv32-unknown-elf-gcc -march=rv32i -mabi=ilp32 -Os
 *          -o cnn_mac_xsc.elf cnn_mac.c
 */

#include "xsc_intrinsics.h"

#define KERNEL_H 3
#define KERNEL_W 3
#define CHANNELS 8
#define STREAM_CHUNKS 8  // 256-bit streams = 8 × 32-bit

// 3×3×8 convolution kernel weights (8-bit, 0-255)
static const unsigned char weights[KERNEL_H][KERNEL_W][CHANNELS] = {
    {{32,64,16,48,80,112,144,176}, {48,96,32,64,96,128,160,192}, {32,64,16,48,80,112,144,176}},
    {{64,128,48,96,128,160,192,224}, {128,192,96,160,192,224,240,248}, {64,128,48,96,128,160,192,224}},
    {{32,64,16,48,80,112,144,176}, {48,96,32,64,96,128,160,192}, {32,64,16,48,80,112,144,176}}
};

// 3×3×8 input patch (8-bit)
static const unsigned char input_patch[KERNEL_H][KERNEL_W][CHANNELS] = {
    {{100,150,120,200,80,160,140,100}, {120,180,140,220,100,180,160,120}, {110,160,130,210,90,170,150,110}},
    {{130,190,150,230,110,190,170,130}, {200,240,180,250,150,220,200,180}, {140,200,160,240,120,200,180,140}},
    {{90,140,110,190,70,150,130,90}, {100,150,120,200,80,160,140,100}, {95,145,115,195,75,155,135,95}}
};

// XSC stochastic CNN MAC
unsigned int cnn_mac_xsc(void) {
    unsigned int total_acc = 0;

    for (int kh = 0; kh < KERNEL_H; kh++) {
        for (int kw = 0; kw < KERNEL_W; kw++) {
            for (int ch = 0; ch < CHANNELS; ch++) {
                // For each weight-input pair, compute stochastic dot product
                unsigned char w = weights[kh][kw][ch];
                unsigned char x = input_patch[kh][kw][ch];

                for (int chunk = 0; chunk < STREAM_CHUNKS; chunk++) {
                    // Generate weight bitstream
                    unsigned int sw = xsc_scgen(
                        (unsigned int)w + chunk * 0x100,
                        (kh * 3 + kw) % 8  // Spatial-based permutation
                    );
                    // Generate input bitstream
                    unsigned int sx = xsc_scgen(
                        (unsigned int)x + chunk * 0x100,
                        (ch + 4) % 8  // Channel-based permutation
                    );

                    // Stochastic multiply-accumulate
                    total_acc = xsc_scdot(sw, sx);
                }
            }
        }
    }

    return total_acc;
}

// Software reference MAC (binary)
int cnn_mac_reference(void) {
    int acc = 0;
    for (int kh = 0; kh < KERNEL_H; kh++) {
        for (int kw = 0; kw < KERNEL_W; kw++) {
            for (int ch = 0; ch < CHANNELS; ch++) {
                acc += (int)weights[kh][kw][ch] * (int)input_patch[kh][kw][ch];
            }
        }
    }
    return acc;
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
    int ref = cnn_mac_reference();
    print_str("CNN-MAC Reference: "); print_dec(ref); print_str("\r\n");

#ifndef BASELINE
    unsigned int xsc = cnn_mac_xsc();
    unsigned int scc = xsc_scrd();
    print_str("CNN-MAC XSC:       "); print_dec(xsc); print_str("\r\n");
    print_str("Final SCC:         "); print_dec(scc); print_str("\r\n");
    // Total SCDOT ops: 3*3*8*8 = 576
    print_str("Total SCDOT ops:   576\r\n");
#endif

    sys_exit(0);
}

void _start(void) __attribute__((section(".text.start")));
void _start(void) {
    asm volatile ("lui sp, %hi(0x00010000)");
    asm volatile ("addi sp, sp, %lo(0x00010000)");
    main();
}
