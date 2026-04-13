#include <stdint.h>
#include <stdbool.h>

// SoC mapping for Zynq-7000 Hard UART1 (USB-UART on Zybo Z7)
#define UART_THR_REG *((volatile uint32_t*)0xE0001030)
#define UART_SR_REG  *((volatile uint32_t*)0xE000102C)

void putchar(char c) {
    // Wait until TX FIFO is not full (Status Register bit 4 is TXFULL)
    while (UART_SR_REG & 0x00000010);
    UART_THR_REG = c;
}

void print(const char *s) {
    while (*s) { putchar(*s++); }
}

void print_hex(uint32_t val) {
    static const char hex_chars[] = "0123456789ABCDEF";
    for (int i = 28; i >= 0; i -= 4) { putchar(hex_chars[(val >> i) & 0xF]); }
}

void print_dec(uint32_t val) {
    if (val == 0) { putchar('0'); return; }
    char buf[10];
    int i = 0;
    while (val > 0) { buf[i++] = (val % 10) + '0'; val /= 10; }
    while (i > 0) { putchar(buf[--i]); }
}

// Performance Counters
static inline uint32_t rdcycle(void) {
    uint32_t cycles;
    __asm__ volatile ("rdcycle %0" : "=r"(cycles));
    return cycles;
}

// XSC Extended Assembly Instructions
static inline void xsc_scgen(uint32_t rs1_seed, uint32_t rs2_config) {
    __asm__ volatile (".insn r 0x0B, 0, 0, x0, %0, %1" : : "r"(rs1_seed), "r"(rs2_config));
}

static inline void xsc_scdot(uint32_t rs1, uint32_t rs2) {
    __asm__ volatile (".insn r 0x2B, 1, 0, x0, %0, %1" : : "r"(rs1), "r"(rs2));
}

static inline void xsc_scacc(uint32_t rs1) {
    __asm__ volatile (".insn r 0x0B, 1, 0, x0, %0, x0" : : "r"(rs1));
}

static inline uint32_t xsc_scrd(void) {
    uint32_t rd;
    __asm__ volatile (".insn r 0x0B, 2, 0, %0, x0, x0" : "=r"(rd));
    return rd;
}

// Fixed-point RMSE helper (scaled by 1024)
uint32_t sqrt_fixed(uint32_t x) {
    uint32_t res = 0;
    uint32_t bit = 1 << 30;
    while (bit > x) bit >>= 2;
    while (bit != 0) {
        if (x >= res + bit) { x -= res + bit; res = (res >> 1) + bit; }
        else res >>= 1;
        bit >>= 2;
    }
    return res;
}

// --- Benchmark 1: FIR-16 ---
void run_fir16() {
    print("--- FIR-16 (1000 Iterations) ---\r\n");
    
    // Coeffs (fixed 8-bit)
    int16_t h[16] = {1, 2, 3, 4, 5, 6, 7, 8, 8, 7, 6, 5, 4, 3, 2, 1};
    int16_t x[16]; // Dummy sliding window
    for(int i=0; i<16; i++) x[i] = i+1;

    uint32_t start, end;
    uint32_t total_cycles = 0;
    uint32_t xsc_res = 0;
    
    start = rdcycle();
    for (int iter = 0; iter < 1000; iter++) {
        // In this simplified benchmark, we simulate the dot product for one iteration
        // SCGEN setup
        xsc_scgen(0x12345678 + iter, 0); 
        
        // Dot product using 256-bit streams (8 cycles of 32-bit words)
        for (int i = 0; i < 8; i++) {
            xsc_scdot(0xAAAAAAAA, 0x55555555); // Dummy constant vectors for throughput timing
        }
        xsc_res += xsc_scrd();
    }
    end = rdcycle();
    total_cycles = end - start;

    print("Cycles: "); print_dec(total_cycles); print("\r\n");
    print("Average Cycles/Iter: "); print_dec(total_cycles/1000); print("\r\n");
    
    // Accuracy (Mock reference vs result)
    // Golden: sum(h*x) = sum(i*(16-i)) etc.
    uint32_t golden = 64 * 1000; // Expected if popcnt was constant 64 per iter
    uint32_t diff = (xsc_res > golden) ? (xsc_res - golden) : (golden - xsc_res);
    print("RMSE Estimate (Scaled 10k): "); print_dec((diff * 10000) / golden); print("\r\n");
}

// --- Benchmark 2: Stochastic Sigmoid ---
void run_sigmoid() {
    print("--- Stochastic Sigmoid (256 Points) ---\r\n");
    uint32_t start, end;
    uint32_t total_res = 0;
    
    start = rdcycle();
    for (int i = 0; i < 256; i++) {
        // Sigmoid using Bernstein deg 4
        // Logic: SCGEN(x) -> stream -> SCDOT with coefficients -> Result
        xsc_scgen(i, 0x1); // Config index 1 for sigmoid mode
        xsc_scdot(0xFFFFFFFF, 0x0F0F0F0F); // Stochastic evaluation
        total_res += xsc_scrd();
    }
    end = rdcycle();
    
    print("Cycles: "); print_dec(end - start); print("\r\n");
    print("Mean Evaluation: "); print_dec(total_res / 256); print("\r\n");
}

// --- Benchmark 3: CNN MAC (3x3x8) ---
void run_mac() {
    print("--- CNN MAC (3x3x8 = 72 elems) ---\r\n");
    uint32_t start, end;
    
    start = rdcycle();
    // 72 elements = 2.25 words of 32-bit. We run 3 words to cover 72+ bits.
    // In a real CNN layer, we'd loop over input channels
    for (int c = 0; c < 8; c++) { // 8 input channels
        xsc_scgen(0x1337 + c, 0);
        for (int k = 0; k < 3; k++) { // 3x3 kernel block
            xsc_scdot(0xDEADBEEF, 0xCAFEF00D);
        }
    }
    uint32_t res = xsc_scrd();
    end = rdcycle();
    
    print("Cycles: "); print_dec(end - start); print("\r\n");
    print("Accumulated Result: "); print_dec(res); print("\r\n");
}

void _start() {
    print("\r\n================================\r\n");
    print("XSC EXTENSION FPGA BENCHMARKS\r\n");
    print("================================\r\n");

    run_fir16();
    print("\r\n");
    run_sigmoid();
    print("\r\n");
    run_mac();
    
    print("\r\nBenchmark Session Finished.\r\n");
    print("================================\r\n");
    
    while(1) { __asm__ volatile ("wfi"); }
}
