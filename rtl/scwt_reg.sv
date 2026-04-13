`timescale 1ns / 1ps
// ============================================================================
// XSC v2 Threshold Register (SCWT)
// Separate from SCC register to maintain read-only invariant
// Software-writable threshold for correlation detection
// ============================================================================


module scwt_reg (
    input  logic        clk,
    input  logic        rst_n,

    // Write interface
    input  logic        wr_en,           // Write enable (from SCWT instruction)
    input  logic signed [15:0]        wr_data,         // 16-bit new threshold value

    // Read interface
    output logic signed [15:0]        threshold        // Current threshold (read by SCC monitor)
);

  logic signed [15:0] threshold_reg;

  // Synchronous write, asynchronous reset to default
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      threshold_reg <= 16'sd1638;  // Reset to default |SCC| > 0.1
    end else if (wr_en) begin
      threshold_reg <= wr_data;
    end
  end

  // Output as combinational read
  assign threshold = threshold_reg;

endmodule : scwt_reg
