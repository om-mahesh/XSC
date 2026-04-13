`timescale 1ns/1ps

module tb_hidden_policy_smoke;
  reg clk = 0;
  reg rst_n = 0;
  reg pcpi_valid = 0;
  reg [31:0] pcpi_insn = 0;
  reg [31:0] pcpi_rs1 = 0;
  reg [31:0] pcpi_rs2 = 0;
  wire pcpi_wr;
  wire [31:0] pcpi_rd;
  wire pcpi_wait;
  wire pcpi_ready;
  wire signed [15:0] probe_scc;
  wire probe_high_corr;
  wire high_corr;

  xsc_top_hidden dut (
      .clk(clk),
      .rst_n(rst_n),
      .pcpi_valid(pcpi_valid),
      .pcpi_insn(pcpi_insn),
      .pcpi_rs1(pcpi_rs1),
      .pcpi_rs2(pcpi_rs2),
      .pcpi_wr(pcpi_wr),
      .pcpi_rd(pcpi_rd),
      .pcpi_wait(pcpi_wait),
      .pcpi_ready(pcpi_ready),
      .probe_scc(probe_scc),
      .probe_high_corr(probe_high_corr),
      .high_corr(high_corr)
  );

  always #5 clk = ~clk;

  function [31:0] build_r_type;
    input [6:0] opcode;
    input [4:0] rd;
    input [2:0] funct3;
    input [4:0] rs1;
    input [4:0] rs2;
    input [6:0] funct7;
    begin
      build_r_type = {funct7, rs2, rs1, funct3, rd, opcode};
    end
  endfunction

  task issue_pcpi;
    input [31:0] insn;
    input [31:0] rs1v;
    input [31:0] rs2v;
    output [31:0] rdv;
    integer k;
    reg seen;
    begin
      pcpi_insn  = insn;
      pcpi_rs1   = rs1v;
      pcpi_rs2   = rs2v;
      pcpi_valid = 1'b1;
      rdv = 32'hDEAD_BEEF;
      seen = 1'b0;
      for (k = 0; k < 400; k = k + 1) begin
        @(posedge clk);
        if (pcpi_ready && !seen) begin
          rdv = pcpi_rd;
          pcpi_valid = 1'b0;
          seen = 1'b1;
          k = 400;
        end
      end
      if (!seen) begin
        $display("FAIL: PCPI timeout");
        $fatal(1);
      end
      pcpi_valid = 1'b0;
      repeat (2) @(posedge clk);
    end
  endtask

  reg [31:0] scgen_insn;
  reg [31:0] scdot_insn;
  reg [31:0] scrd_insn;
  reg [31:0] a0, a1, b0, b1;
  reg [31:0] rtmp;

  initial begin
    #2000000;
    $display("FAIL: hidden-policy smoke global timeout");
    $fatal(1);
  end

  initial begin
    scgen_insn = build_r_type(7'h0B, 5'd1, 3'b000, 5'd1, 5'd2, 7'd0);
    scdot_insn = build_r_type(7'h2B, 5'd1, 3'b001, 5'd1, 5'd2, 7'd0);
    scrd_insn  = build_r_type(7'h0B, 5'd1, 3'b010, 5'd0, 5'd0, 7'd0);

    repeat (5) @(posedge clk);
    rst_n = 1'b1;
    repeat (5) @(posedge clk);

    $display("TB: start hidden-policy smoke");
    // In hidden-policy mode, SCRD must return zero.
    issue_pcpi(scrd_insn, 32'd0, 32'd0, rtmp);
    if (rtmp !== 32'd0) begin
      $display("FAIL: SCRD expected 0 in hidden mode, got %08x", rtmp);
      $fatal(1);
    end

    $display("TB: SCRD check done");
    // SCGEN should use internal alternating policy, not caller rs2.
    issue_pcpi(scgen_insn, 32'hBEEF, 32'd0, a0);
    issue_pcpi(scgen_insn, 32'hBEEF, 32'd7, a1);
    issue_pcpi(scgen_insn, 32'hBEEF, 32'd0, b0);
    issue_pcpi(scgen_insn, 32'hBEEF, 32'd7, b1);

    // Alternate calls should differ even with same seed; pairs (a0,b0) and (a1,b1) should match.
    if (a0 === a1) begin
      $display("FAIL: hidden-policy SCGEN did not alternate internal policy");
      $fatal(1);
    end
    if (a0 !== b0 || a1 !== b1) begin
      $display("FAIL: hidden-policy alternation pattern not stable");
      $fatal(1);
    end

    $display("TB: SCGEN alternation check done");
    // Force high-correlation indication and issue one SCDOT to exercise bump logic.
    force dut.high_corr = 1'b1;
    issue_pcpi(scdot_insn, 32'hDEADBEEF, 32'hDEADBEEF, rtmp);
    release dut.high_corr;

    $display("TB: correlation pressure check done");
    // After correlation pressure, alternating streams should move from initial values.
    issue_pcpi(scgen_insn, 32'hBEEF, 32'd0, a0);
    issue_pcpi(scgen_insn, 32'hBEEF, 32'd7, a1);
    if (a0 === b0 && a1 === b1) begin
      $display("FAIL: internal hidden-policy permutation state did not react");
      $fatal(1);
    end

    $display("PASS: hidden-policy smoke checks");
    $finish;
  end
endmodule
