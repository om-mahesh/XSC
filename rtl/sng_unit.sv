`timescale 1ns / 1ps
// ============================================================================
// XSC v2 SNG Unit — Stochastic Number Generator
// Sequential 16-bit Galois LFSR with 8 tap permutations
// Generates 32-bit bitstream over 32 cycles (sequential, not combinational)
// ============================================================================


module sng_unit (
    input  logic        clk,
    input  logic        rst_n,

    // Control interface
    input  logic        start,           // Trigger SCGEN operation
    input  logic [15:0]       seed,            // Input seed from rs1[15:0]
    input  logic [2:0]  perm_sel,        // Permutation index from rs2[2:0]

    // Output interface
    output logic [31:0] bitstream,       // 32-bit packed bitstream output
    output logic        valid            // Asserted for 1 cycle when complete
);

  // ---- LFSR State Machine ----
  typedef enum logic [1:0] {
    S_IDLE  = 2'b00,
    S_SHIFT = 2'b01,
    S_DONE  = 2'b10
  } state_t;

  state_t state, next_state;
  logic [15:0] lfsr_state, next_lfsr_state;
  logic [4:0] bit_count, next_bit_count;    // Count 0..31 (5 bits)
  logic [31:0] next_bitstream;

  // ---- Permutation multiplexer ----
  // Returns 1-bit permuted output from LFSR state
  logic permuted_bit;
  always_comb begin
    case (perm_sel)
      3'd0: permuted_bit = lfsr_state[0];              // Tap position 0
      3'd1: permuted_bit = lfsr_state[3];              // Tap position 3
      3'd2: permuted_bit = lfsr_state[7];              // Tap position 7
      3'd3: permuted_bit = lfsr_state[11];             // Tap position 11
      3'd4: permuted_bit = lfsr_state[0] ^ lfsr_state[8];     // XOR: half-period separation
      3'd5: permuted_bit = lfsr_state[2] ^ lfsr_state[10];    // XOR: half-period separation
      3'd6: permuted_bit = lfsr_state[4] ^ lfsr_state[12];    // XOR: half-period separation
      3'd7: permuted_bit = lfsr_state[6] ^ lfsr_state[14];    // XOR: half-period separation
      default: permuted_bit = 1'b0;
    endcase
  end

  // ---- LFSR Step Function (combinational) ----
  // Galois right-shift LFSR: feedback from LSB
  // Polynomial: x^16 + x^14 + x^13 + x^11 + 1
  // Feedback taps: [15, 13, 12, 10]
  function logic [15:0] lfsr_step(input logic [15:0] state);
    logic feedback;
    logic [15:0] shifted;
    feedback = state[0];
    shifted = {1'b0, state[15:1]};  // Right shift
    if (feedback) begin
      lfsr_step = shifted ^ 16'hB400;
    end else begin
      lfsr_step = shifted;
    end
  endfunction

  // ---- Main state machine ----
  always_comb begin
    next_state = state;
    next_lfsr_state = lfsr_state;
    next_bit_count = bit_count;
    next_bitstream = bitstream;
    valid = 1'b0;

    case (state)
      S_IDLE: begin
        if (start) begin
          next_state = S_SHIFT;
          // Load seed, with zero-seed guard
          if (seed == 16'h0000) begin
            next_lfsr_state = 16'h0001;
          end else begin
            next_lfsr_state = seed;
          end
          next_bit_count = 5'd0;
          next_bitstream = 32'd0;
        end
      end

      S_SHIFT: begin
        // Shift out one bit per cycle
        next_bitstream[bit_count] = permuted_bit;
        next_lfsr_state = lfsr_step(lfsr_state);

        if (bit_count == 5'd31) begin
          // Done shifting 32 bits
          next_state = S_DONE;
        end else begin
          next_bit_count = bit_count + 5'd1;
        end
      end

      S_DONE: begin
        valid = 1'b1;
        next_state = S_IDLE;
      end

      default: next_state = S_IDLE;
    endcase
  end

  // ---- Sequential logic (synchronous) ----
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= S_IDLE;
      lfsr_state <= 16'h0001;
      bit_count <= 5'd0;
      bitstream <= 32'd0;
    end else begin
      state <= next_state;
      lfsr_state <= next_lfsr_state;
      bit_count <= next_bit_count;
      bitstream <= next_bitstream;
    end
  end

endmodule : sng_unit
