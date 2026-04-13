// Formal: SCWT may change threshold_reg; scc_reg must not change on cycles
// where only the threshold register is written (valid=0, no samples).
// BMC: no stochastic samples, SCC stays at reset trajectory.

module fv_scc_readonly (
    input logic clk,
    input logic rst_n,
    input logic wr_en,
    input logic signed [15:0] wr_data
);

  logic valid;
  logic sample_a;
  logic sample_b;
  logic signed [15:0] threshold;
  logic signed [15:0] scc_reg;
  logic high_corr;

  assign valid    = 1'b0;
  assign sample_a = 1'b0;
  assign sample_b = 1'b0;

  scwt_reg u_thr (
      .clk      (clk),
      .rst_n    (rst_n),
      .wr_en    (wr_en),
      .wr_data  (wr_data),
      .threshold(threshold)
  );

  scc_monitor u_scc (
      .clk      (clk),
      .rst_n    (rst_n),
      .valid    (valid),
      .sample_a (sample_a),
      .sample_b (sample_b),
      .threshold(threshold),
      .scc_reg  (scc_reg),
      .high_corr(high_corr)
  );

  // wr_en |=> scc_reg unchanged next cycle (shadow FF avoids $past in SMT)
  logic signed [15:0] scc_d;
  logic                 wr_d;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      scc_d <= 16'sd0;
      wr_d  <= 1'b0;
    end else begin
      scc_d <= scc_reg;
      wr_d  <= wr_en;
    end
  end

  always_ff @(posedge clk) begin
    if (rst_n && wr_d)
      assert (scc_reg == scc_d);
  end

endmodule
