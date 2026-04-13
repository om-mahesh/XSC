// Formal: identical valid bitstreams ⇒ SCC magnitude reaches default threshold
// (counter hits 64 matching samples; then scc_reg must be at least threshold).

module fv_scc_monotone (
    input logic clk,
    input logic rst_n
);

  logic valid;
  logic sample_a;
  logic sample_b;
  logic signed [15:0] threshold;
  logic signed [15:0] scc_reg;
  logic high_corr;

  assign threshold = 16'sd1638;

  // Constrain stimulus: after reset, always feed matching 1-bits (undriven nets are worthless in BMC).
  assign valid    = rst_n;
  assign sample_a = 1'b1;
  assign sample_b = 1'b1;

  scc_monitor dut (
      .clk      (clk),
      .rst_n    (rst_n),
      .valid    (valid),
      .sample_a (sample_a),
      .sample_b (sample_b),
      .threshold(threshold),
      .scc_reg  (scc_reg),
      .high_corr(high_corr)
  );

  logic [6:0] match_streak;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      match_streak <= 7'd0;
    end else begin
      if (valid && (sample_a === sample_b)) begin
        if (match_streak < 7'd64)
          match_streak <= match_streak + 7'd1;
      end else
        match_streak <= 7'd0;
    end
  end

  // After 64 consecutive matching samples, SCC saturates to +1.0 (Q1.14)
  always_ff @(posedge clk) begin
    if (rst_n && (match_streak == 7'd64))
      assert (scc_reg >= threshold);
  end

endmodule
