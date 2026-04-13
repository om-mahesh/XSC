`timescale 1ns / 1ps
// ============================================================================
// XSC v2 Top Module — PicoRV32 PCPI Interface Wrapper
// Decodes 5 instructions: SCGEN, SCDOT, SCACC, SCRD, SCWT
// Routes to appropriate sub-blocks (SNG, SCDOT, SCC monitor, threshold register)
// ============================================================================

module xsc_top #(
    parameter bit HIDDEN_POLICY = 1'b0
) (
    input  logic        clk,
    input  logic        rst_n,

    // PicoRV32 PCPI Interface
    input  logic        pcpi_valid,
    input  logic [31:0] pcpi_insn,
    input  logic [31:0] pcpi_rs1,
    input  logic [31:0] pcpi_rs2,

    output logic        pcpi_wr,
    output logic [31:0] pcpi_rd,
    output logic        pcpi_wait,
    output logic        pcpi_ready,

    // FPGA ILA / LED tie-off (optional)
    output wire  signed [15:0] probe_scc,
    output wire                probe_high_corr,
    // Direct tap for board LED (PicoRV32 wrapper)
    output logic               high_corr
);

  // ---- Instruction decode ----
  logic [6:0] opcode;
  logic [2:0] funct3;
  logic [6:0] funct7;
  xsc_pkg::instruction_t instr_type;

  always_comb begin
    opcode = pcpi_insn[6:0];
    funct3 = pcpi_insn[14:12];
    funct7 = pcpi_insn[31:25];

    // Decode uses raw funct3 literals (Icarus: package symbols in case labels can mis-elaborate)
    if (opcode == xsc_pkg::OPCODE_CUSTOM0) begin
      case (funct3)
        3'b000: instr_type = xsc_pkg::INSTR_SCGEN;
        3'b001: instr_type = xsc_pkg::INSTR_SCACC;
        3'b010: instr_type = xsc_pkg::INSTR_SCRD;
        3'b011: instr_type = xsc_pkg::INSTR_SCWT;
        default: instr_type = xsc_pkg::INSTR_NONE;
      endcase
    end else if (opcode == xsc_pkg::OPCODE_CUSTOM1) begin
      if (funct3 == 3'b001)
        instr_type = xsc_pkg::INSTR_SCDOT;
      else
        instr_type = xsc_pkg::INSTR_NONE;
    end else begin
      instr_type = xsc_pkg::INSTR_NONE;
    end
  end

  logic is_xsc;
  assign is_xsc = (instr_type != 5'd31);  // INSTR_NONE

  // ---- State Machine ----
  typedef enum logic [2:0] {
    S_IDLE  = 3'b000,
    S_SCGEN = 3'b001,
    S_SCDOT = 3'b010,
    S_SCACC = 3'b011,
    S_SCRD  = 3'b100,
    S_SCWT  = 3'b101,
    S_DONE  = 3'b110
  } state_t;

  state_t state, next_state;

  // ---- Sub-module instances and signals ----

  // SNG Unit
  logic        sng_start;
  logic [15:0] sng_seed;
  logic [2:0]  sng_perm_req;
  logic [2:0]  sng_perm_eff;
  logic [31:0] sng_bitstream;
  logic        sng_valid;

  // Hidden-policy state (internal permutation policy, not software-visible)
  logic [2:0] hidden_perm_a;
  logic [2:0] hidden_perm_b;
  logic       hidden_scgen_sel;

  sng_unit u_sng (
    .clk        (clk),
    .rst_n      (rst_n),
    .start      (sng_start),
    .seed       (sng_seed),
    .perm_sel   (sng_perm_eff),
    .bitstream  (sng_bitstream),
    .valid      (sng_valid)
  );

  // SCDOT Unit
  logic        dot_start;
  logic        acc_start;
  logic        acc_clear;
  logic [31:0]        dot_result;
  logic        dot_done;
  logic        dot_stall;
  logic        dot_scc_valid;
  logic        dot_scc_bit_a;
  logic        dot_scc_bit_b;

  scdot_unit u_scdot (
    .clk        (clk),
    .rst_n      (rst_n),
    .start_dot  (dot_start),
    .start_acc  (acc_start),
    .sync_clear (acc_clear),
    .rs1        (pcpi_rs1),
    .rs2        (pcpi_rs2),
    .high_corr  (high_corr),
    .result     (dot_result),
    .done       (dot_done),
    .stall      (dot_stall),
    .scc_valid  (dot_scc_valid),
    .scc_bit_a  (dot_scc_bit_a),
    .scc_bit_b  (dot_scc_bit_b)
  );

  // SCC Monitor
  logic signed [15:0]        scc_estimate;
  logic signed [15:0]        threshold;

  scc_monitor u_scc (
      .clk       (clk),
      .rst_n     (rst_n),
      .valid     (dot_scc_valid),
      .sample_a  (dot_scc_bit_a),
      .sample_b  (dot_scc_bit_b),
      .threshold (threshold),
      .scc_reg   (scc_estimate),
      .high_corr (high_corr)
  );

  // Threshold Register
  logic        scwt_wr_en;

  scwt_reg u_threshold (
    .clk      (clk),
    .rst_n    (rst_n),
    .wr_en    (scwt_wr_en),
    .wr_data  (pcpi_rs1[15:0]),
    .threshold(threshold)
  );

  // ---- Extract input fields ----
  assign sng_seed = pcpi_rs1[15:0];
  assign sng_perm_req = pcpi_rs2[2:0];
  assign sng_perm_eff = HIDDEN_POLICY ? (hidden_scgen_sel ? hidden_perm_b : hidden_perm_a) : sng_perm_req;

  // Next-cycle PCPI result (ready/rd/wr) so monitors see a full clock of valid handshake
  logic        pcpi_wr_nxt;
  logic [31:0] pcpi_rd_nxt;
  logic        pcpi_ready_nxt;

  // ---- FSM Logic ----
  always_comb begin
    next_state = state;
    pcpi_wr_nxt = 1'b0;
    pcpi_rd_nxt = 32'd0;
    pcpi_wait = 1'b0;
    pcpi_ready_nxt = 1'b0;

    sng_start = 1'b0;
    dot_start = 1'b0;
    acc_start = 1'b0;
    acc_clear = 1'b0;
    scwt_wr_en = 1'b0;

    case (state)
      S_IDLE: begin
        if (pcpi_valid && is_xsc) begin
          pcpi_wait = 1'b1;

          // SCDOT opcode + funct7=0x7E: clear accumulator only (HIL / multi-test)
          if (instr_type == 5'd1 && funct7 == 7'h7E) begin
            acc_clear = 1'b1;
            pcpi_rd_nxt = 32'd0;
            pcpi_wr_nxt = 1'b1;
            pcpi_ready_nxt = 1'b1;
            pcpi_wait = 1'b0;
            next_state = S_DONE;
          end else if (instr_type == 5'd0) begin  // INSTR_SCGEN
            sng_start = 1'b1;
            next_state = S_SCGEN;
          end else if (instr_type == 5'd1) begin  // INSTR_SCDOT
            dot_start = 1'b1;
            if (dot_done) begin
              pcpi_rd_nxt = dot_result;
              pcpi_wr_nxt = 1'b1;
              pcpi_ready_nxt = 1'b1;
              pcpi_wait = 1'b0;
              next_state = S_DONE;
            end else begin
              next_state = S_SCDOT;
            end
          end else if (instr_type == 5'd2) begin  // INSTR_SCACC
            acc_start = 1'b1;
            if (dot_done) begin
              pcpi_rd_nxt = dot_result;
              pcpi_wr_nxt = 1'b1;
              pcpi_ready_nxt = 1'b1;
              pcpi_wait = 1'b0;
              next_state = S_DONE;
            end else begin
              next_state = S_SCACC;
            end
          end else if (instr_type == 5'd3) begin  // INSTR_SCRD
            // funct7==1: read threshold (FPGA bring-up); else SCC estimate
            if (HIDDEN_POLICY) begin
              // Hidden-policy baseline: SCC is not software-visible.
              pcpi_rd_nxt = 32'd0;
            end else begin
              if (funct7 == 7'd1) begin
                pcpi_rd_nxt = {16'd0, threshold};
              end else begin
                pcpi_rd_nxt = {16'd0, scc_estimate};
              end
            end
            pcpi_wr_nxt = 1'b1;
            pcpi_ready_nxt = 1'b1;
            pcpi_wait = 1'b0;
            next_state = S_DONE;
          end else if (instr_type == 5'd4) begin  // INSTR_SCWT
            scwt_wr_en = HIDDEN_POLICY ? 1'b0 : 1'b1;
            pcpi_rd_nxt = 32'd0;
            pcpi_wr_nxt = 1'b1;
            pcpi_ready_nxt = 1'b1;
            pcpi_wait = 1'b0;
            next_state = S_DONE;
          end else begin
            next_state = S_IDLE;
          end
        end
      end

      S_SCGEN: begin
        // Wait for SNG to complete
        if (sng_valid) begin
          pcpi_rd_nxt = sng_bitstream;
          pcpi_wr_nxt = 1'b1;
          pcpi_ready_nxt = 1'b1;
          pcpi_wait = 1'b0;
          next_state = S_DONE;
        end else begin
          pcpi_wait = 1'b1;
        end
      end

      S_SCDOT: begin
        // Wait for SCDOT to complete (may stall 1 cycle)
        if (dot_done) begin
          pcpi_rd_nxt = dot_result;
          pcpi_wr_nxt = 1'b1;
          pcpi_ready_nxt = 1'b1;
          pcpi_wait = 1'b0;
          next_state = S_DONE;
        end else begin
          pcpi_wait = 1'b1;
        end
      end

      S_SCACC: begin
        // Wait for SCACC to complete
        if (dot_done) begin
          pcpi_rd_nxt = dot_result;
          pcpi_wr_nxt = 1'b1;
          pcpi_ready_nxt = 1'b1;
          pcpi_wait = 1'b0;
          next_state = S_DONE;
        end else begin
          pcpi_wait = 1'b1;
        end
      end

      S_DONE: begin
        // Return to idle next cycle
        pcpi_wr_nxt = 1'b0;
        pcpi_ready_nxt = 1'b0;
        pcpi_wait = 1'b0;
        next_state = S_IDLE;
      end

      default: begin
        next_state = S_IDLE;
      end
    endcase
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      pcpi_wr    <= 1'b0;
      pcpi_rd    <= 32'd0;
      pcpi_ready <= 1'b0;
    end else begin
      pcpi_wr    <= pcpi_wr_nxt;
      pcpi_rd    <= pcpi_rd_nxt;
      pcpi_ready <= pcpi_ready_nxt;
    end
  end

  // ---- Sequential state update ----
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= S_IDLE;
    end else begin
      state <= next_state;
    end
  end

  // Hidden-policy baseline controller:
  // - Alternate SCGEN requests across internal A/B permutation states.
  // - On each completed SCDOT with high correlation, bump both internal permutations.
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      hidden_perm_a <= 3'd0;
      hidden_perm_b <= 3'd1;
      hidden_scgen_sel <= 1'b0;
    end else if (HIDDEN_POLICY) begin
      if (state == S_SCGEN && sng_valid) begin
        hidden_scgen_sel <= ~hidden_scgen_sel;
      end
      if (state == S_SCDOT && dot_done && high_corr) begin
        hidden_perm_a <= hidden_perm_a + 3'd1;
        hidden_perm_b <= hidden_perm_b + 3'd1;
      end
    end
  end

  assign probe_scc       = scc_estimate;
  assign probe_high_corr = high_corr;

endmodule : xsc_top
