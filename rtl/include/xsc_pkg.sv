// ============================================================================
// XSC v2 Package — Parameters, Types, and Constants
// ============================================================================

package xsc_pkg;

  // ---- Global parameters ----
  localparam int SCC_WIDTH   = 16;   // SCC register bit width (Q1.14)
  localparam int WINDOW_W    = 32;   // Sliding window size for SCC (32: synthesis timing Fix C)
  localparam int ACC_WIDTH   = 32;   // Accumulator bit width
  localparam int N_PERM      = 8;    // Number of LFSR permutations
  localparam int LFSR_WIDTH  = 16;   // LFSR state width
  localparam int POPCOUNT_W  = 6;    // Popcount result width (0..32)

  // Default threshold: |SCC| > 0.1 in Q1.14 format
  // 0.1 * 16384 = 1638.4 ≈ 1638 = 0x066E
  localparam logic [SCC_WIDTH-1:0] THRESHOLD_DEFAULT = 16'sd1638;

  // LFSR polynomial: x^16 + x^14 + x^13 + x^11 + 1
  // Feedback taps (Galois right-shift): bits [15, 13, 12, 10]
  localparam logic [LFSR_WIDTH-1:0] LFSR_POLY = 16'hB400;

  // ---- Type definitions ----
  typedef logic signed [SCC_WIDTH-1:0] scc_t;      // SCC value (Q1.14)
  typedef logic [ACC_WIDTH-1:0] acc_t;             // Accumulator value
  typedef logic [LFSR_WIDTH-1:0] lfsr_t;           // LFSR state
  typedef logic [POPCOUNT_W-1:0] popcount_t;       // Popcount result

  // ---- Instruction types ----
  typedef enum logic [4:0] {
    INSTR_SCGEN = 5'b00000,
    INSTR_SCDOT = 5'b00001,
    INSTR_SCACC = 5'b00010,
    INSTR_SCRD  = 5'b00011,
    INSTR_SCWT  = 5'b00100,
    INSTR_NONE  = 5'b11111
  } instruction_t;

  // ---- PCPI opcodes and funct fields ----
  localparam logic [6:0] OPCODE_CUSTOM0 = 7'b0001011;  // 0x0B
  localparam logic [6:0] OPCODE_CUSTOM1 = 7'b0101011;  // 0x2B

  localparam logic [2:0] FUNCT3_SCGEN = 3'b000;
  // funct3=001: SCACC on custom-0, SCDOT on custom-1 (same f3, opcode disambiguates)
  localparam logic [2:0] FUNCT3_SCDOT = 3'b001;
  localparam logic [2:0] FUNCT3_SCRD  = 3'b010;
  localparam logic [2:0] FUNCT3_SCWT  = 3'b011;

endpackage : xsc_pkg
