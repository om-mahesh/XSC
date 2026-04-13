`timescale 1ns / 1ps
// Hidden-policy baseline wrapper for xsc_top.
// Correlation control remains inside hardware; software cannot observe/control SCC.

module xsc_top_hidden (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        pcpi_valid,
    input  logic [31:0] pcpi_insn,
    input  logic [31:0] pcpi_rs1,
    input  logic [31:0] pcpi_rs2,
    output logic        pcpi_wr,
    output logic [31:0] pcpi_rd,
    output logic        pcpi_wait,
    output logic        pcpi_ready,
    output wire  signed [15:0] probe_scc,
    output wire                probe_high_corr,
    output logic               high_corr
);

  xsc_top #(
      .HIDDEN_POLICY(1'b1)
  ) u_hidden (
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

endmodule : xsc_top_hidden
