`timescale 1ns / 1ps
// ============================================================================
// XSC v2 SCDOT Unit — Dot Product with Popcount and Accumulator
// Implements SCDOT (AND+popcount) and SCACC (popcount only)
// 32-bit accumulator with stall logic for high correlation
// ============================================================================


module scdot_unit (
    input  logic        clk,
    input  logic        rst_n,

    // Control interface
    input  logic        start_dot,       // Trigger SCDOT operation
    input  logic        start_acc,       // Trigger SCACC operation
    input  logic        sync_clear,      // Synchronous accumulator clear
    input  logic [31:0] rs1,             // Bitstream A
    input  logic [31:0] rs2,             // Bitstream B
    input  logic        high_corr,       // Correlation flag from SCC monitor

    // Output interface
    output logic [31:0]        result,          // Accumulated result (32-bit)
    output logic        done,            // Operation complete
    output logic        stall,           // Stall indicator

    // SCC Monitor feeding (bit-serial output of bitstreams)
    output logic        scc_valid,       // Valid bit for SCC monitor
    output logic        scc_bit_a,       // Serialized stream A
    output logic        scc_bit_b        // Serialized stream B
);

  // ---- 32-bit AND Product ----
  logic [31:0] and_product;
  always_comb begin
    and_product = rs1 & rs2;
  end

  // ---- Wallace Tree Popcount for 32 bits ----
  // Structure: [3:0] → [7:4] → [11:8] → [15:12] → [19:16] → [23:20] → [27:24] → [31:28]
  // Each group of 4 bits → 3-bit count
  // Then sum 8 counts hierarchically

  logic [2:0] pc0, pc1, pc2, pc3, pc4, pc5, pc6, pc7;  // Per-nibble popcounts

  // Per-bit sums as continuous assigns (Icarus: no functions + part selects inside always_comb)
  assign pc0 = {2'd0, and_product[0]} + {2'd0, and_product[1]} + {2'd0, and_product[2]} +
      {2'd0, and_product[3]};
  assign pc1 = {2'd0, and_product[4]} + {2'd0, and_product[5]} + {2'd0, and_product[6]} +
      {2'd0, and_product[7]};
  assign pc2 = {2'd0, and_product[8]} + {2'd0, and_product[9]} + {2'd0, and_product[10]} +
      {2'd0, and_product[11]};
  assign pc3 = {2'd0, and_product[12]} + {2'd0, and_product[13]} + {2'd0, and_product[14]} +
      {2'd0, and_product[15]};
  assign pc4 = {2'd0, and_product[16]} + {2'd0, and_product[17]} + {2'd0, and_product[18]} +
      {2'd0, and_product[19]};
  assign pc5 = {2'd0, and_product[20]} + {2'd0, and_product[21]} + {2'd0, and_product[22]} +
      {2'd0, and_product[23]};
  assign pc6 = {2'd0, and_product[24]} + {2'd0, and_product[25]} + {2'd0, and_product[26]} +
      {2'd0, and_product[27]};
  assign pc7 = {2'd0, and_product[28]} + {2'd0, and_product[29]} + {2'd0, and_product[30]} +
      {2'd0, and_product[31]};

  // Hierarchical sum of 8 3-bit counts
  logic [4:0] sum_01, sum_23, sum_45, sum_67;  // 5-bit intermediate sums
  logic [5:0] sum_0123, sum_4567;              // 6-bit sums
  logic [6:0] total_popcount_32;               // Final 7-bit sum (0..32)

  always_comb begin
    sum_01 = {2'b0, pc0} + {2'b0, pc1};
    sum_23 = {2'b0, pc2} + {2'b0, pc3};
    sum_45 = {2'b0, pc4} + {2'b0, pc5};
    sum_67 = {2'b0, pc6} + {2'b0, pc7};

    sum_0123 = {1'b0, sum_01} + {1'b0, sum_23};
    sum_4567 = {1'b0, sum_45} + {1'b0, sum_67};

    total_popcount_32 = {1'b0, sum_0123} + {1'b0, sum_4567};
  end

  // For SCACC: popcount of rs1 only (skip AND)
  logic [2:0] sa0, sa1, sa2, sa3, sa4, sa5, sa6, sa7;
  logic [6:0] single_popcount;

  assign sa0 = {2'd0, rs1[0]} + {2'd0, rs1[1]} + {2'd0, rs1[2]} + {2'd0, rs1[3]};
  assign sa1 = {2'd0, rs1[4]} + {2'd0, rs1[5]} + {2'd0, rs1[6]} + {2'd0, rs1[7]};
  assign sa2 = {2'd0, rs1[8]} + {2'd0, rs1[9]} + {2'd0, rs1[10]} + {2'd0, rs1[11]};
  assign sa3 = {2'd0, rs1[12]} + {2'd0, rs1[13]} + {2'd0, rs1[14]} + {2'd0, rs1[15]};
  assign sa4 = {2'd0, rs1[16]} + {2'd0, rs1[17]} + {2'd0, rs1[18]} + {2'd0, rs1[19]};
  assign sa5 = {2'd0, rs1[20]} + {2'd0, rs1[21]} + {2'd0, rs1[22]} + {2'd0, rs1[23]};
  assign sa6 = {2'd0, rs1[24]} + {2'd0, rs1[25]} + {2'd0, rs1[26]} + {2'd0, rs1[27]};
  assign sa7 = {2'd0, rs1[28]} + {2'd0, rs1[29]} + {2'd0, rs1[30]} + {2'd0, rs1[31]};

  always_comb begin
    single_popcount = {1'b0, {2'b0, sa0} + {2'b0, sa1} + {2'b0, sa2} + {2'b0, sa3}}
                    + {1'b0, {2'b0, sa4} + {2'b0, sa5} + {2'b0, sa6} + {2'b0, sa7}};
  end

  // ---- 32-bit Accumulator ----
  logic [31:0] accumulator, next_accumulator;

  // ---- Stall State Machine ----
  typedef enum logic [1:0] {
    S_IDLE   = 2'b00,
    S_EXEC   = 2'b01,
    S_STALLED = 2'b10
  } state_t;

  state_t state, next_state;

  // Choose which popcount to use
  logic [6:0] popcount_sel;
  always_comb begin
    popcount_sel = start_acc ? single_popcount : total_popcount_32;
  end

  // Main FSM for stall logic
  always_comb begin
    next_state = state;
    next_accumulator = accumulator;
    done = 1'b0;
    stall = 1'b0;
    result = accumulator;

    case (state)
      S_IDLE: begin
        if (start_dot || start_acc) begin
          if (high_corr) begin
            // Stall 1 cycle due to high correlation
            next_state = S_STALLED;
            stall = 1'b1;
          end else begin
            // Normal operation: accumulate and complete
            next_accumulator = accumulator + {{25{1'b0}}, popcount_sel};
            result = next_accumulator;
            done = 1'b1;
          end
        end
      end

      S_STALLED: begin
        // After stall cycle, complete the operation
        next_accumulator = accumulator + {{25{1'b0}}, popcount_sel};
        result = next_accumulator;
        done = 1'b1;
        next_state = S_IDLE;
      end

      default: next_state = S_IDLE;
    endcase

    // Synchronous clear overrides accumulation
    if (sync_clear) begin
      next_accumulator = 32'd0;
    end
  end

  // ---- Sequential logic ----
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= S_IDLE;
      accumulator <= 32'd0;
    end else begin
      state <= next_state;
      accumulator <= next_accumulator;
    end
  end

  // ---- SCC Monitor Feeding (Bit-serial) ----
  // Serialize rs1 and rs2 over 32 cycles for correlation tracking

  typedef enum logic [1:0] {
    F_IDLE   = 2'b00,
    F_FEEDING = 2'b01
  } feed_state_t;

  feed_state_t feed_state, next_feed_state;
  logic [31:0] scc_a_buf, scc_b_buf;
  logic [4:0] bit_index;

  assign scc_valid = (feed_state == F_FEEDING);
  assign scc_bit_a = scc_a_buf[bit_index];
  assign scc_bit_b = scc_b_buf[bit_index];

  always_comb begin
    next_feed_state = feed_state;

    case (feed_state)
      F_IDLE: begin
        // Start feeding on SCDOT trigger (with or without high_corr)
        if (start_dot) begin
          next_feed_state = F_FEEDING;
        end
      end

      F_FEEDING: begin
        // Continue feeding until all 32 bits sent
        // Done when bit_index reaches 31 (on the 32nd cycle)
        if (bit_index == 5'd31) begin
          next_feed_state = F_IDLE;
        end
      end

      default: next_feed_state = F_IDLE;
    endcase
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      feed_state <= F_IDLE;
      scc_a_buf <= 32'd0;
      scc_b_buf <= 32'd0;
      bit_index <= 5'd0;
    end else begin
      feed_state <= next_feed_state;

      if (next_feed_state == F_FEEDING && feed_state == F_IDLE) begin
        // Load new buffers
        scc_a_buf <= rs1;
        scc_b_buf <= rs2;
        bit_index <= 5'd0;
      end else if (feed_state == F_FEEDING) begin
        // Increment bit index
        if (bit_index < 5'd31) begin
          bit_index <= bit_index + 5'd1;
        end else begin
          bit_index <= 5'd0;
        end
      end
    end
  end

endmodule : scdot_unit
