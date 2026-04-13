`timescale 1ns / 1ps
// ============================================================================
// XSC SCC Monitor — Stochastic Correlation Coefficient Estimator
// Sliding WINDOW_W-sample windows (xsc_pkg::WINDOW_W) + division-free SCC
// Approximates Pearson when P(X=1)≈P(Y=1)≈0.5: denom ≈ N²/4 (paper/hardware.tex)
// ============================================================================

module scc_monitor (
    input  logic        clk,
    input  logic        rst_n,

    input  logic        valid,
    input  logic        sample_a,
    input  logic        sample_b,

    input  logic signed [15:0] threshold,

    output logic signed [15:0] scc_reg,
    output logic        high_corr
);
  parameter int SCC_FRAC_BITS = 14;

  localparam int W = xsc_pkg::WINDOW_W;
  localparam int W_LOG = $clog2(W);
  localparam int WARM_HALF = W / 2;

  logic [W-1:0] window_a, window_b;
  logic [6:0] cnt_a, cnt_b, cnt_ab;
  logic [6:0] sample_count;

  always_comb begin
    cnt_a  = 7'($countones(window_a));
    cnt_b  = 7'($countones(window_b));
    cnt_ab = 7'($countones(window_a & window_b));
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      window_a <= {W{1'b0}};
      window_b <= {W{1'b0}};
      sample_count <= 7'd0;
    end else if (valid) begin
      window_a <= {window_a[W-2:0], sample_a};
      window_b <= {window_b[W-2:0], sample_b};

      if (sample_count < 7'(W)) begin
        sample_count <= sample_count + 7'd1;
      end
    end
  end

  // numerator = N * cnt_ab - cnt_a * cnt_b
  logic signed [20:0] numerator;
  always_comb begin
    logic [12:0] n_times_ab;
    logic [12:0] pa_times_pb;

    n_times_ab = cnt_ab << W_LOG;
    pa_times_pb = cnt_a * cnt_b;
    numerator = $signed({1'b0, n_times_ab}) - $signed({1'b0, pa_times_pb});
  end

  // P≈0.5: ŜCC ≈ numerator / (W²/4); Q1.14: numerator * (4·16384)/(W·W). For WINDOW_W=32 → ×64 (shifts).
  logic signed [31:0] scc_scaled;
  logic signed [31:0] scc_scaled_q;
  logic signed [15:0] scc_clamped;
  logic signed [15:0] thr_abs;
  localparam int SCC_QSHIFT = (SCC_FRAC_BITS >= 14) ? 0 : (14 - SCC_FRAC_BITS);

  localparam int SCC_SCALE_IN_Q114 = (4 * 16384) / (W * W);

  always_comb begin
    scc_scaled = 32'($signed(numerator) * SCC_SCALE_IN_Q114);
  end

  always_comb begin
    if (SCC_QSHIFT == 0) begin
      scc_scaled_q = scc_scaled;
    end else begin
      // Quantize estimate to emulate narrower fixed-point SCC precision.
      scc_scaled_q = (scc_scaled >>> SCC_QSHIFT) <<< SCC_QSHIFT;
    end
  end

  always_comb begin
    if (scc_scaled_q > 32'sd32767) begin
      scc_clamped = 16'sd32767;
    end else if (scc_scaled_q < -32'sd32768) begin
      scc_clamped = -16'sd32768;
    end else begin
      scc_clamped = scc_scaled_q[15:0];
    end
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      scc_reg <= 16'sd0;
    end else begin
      if (sample_count >= 7'(WARM_HALF)) begin
        scc_reg <= scc_clamped;
      end else begin
        scc_reg <= 16'sd0;
      end
    end
  end

  assign thr_abs = threshold[15] ? $signed(-threshold) : threshold;

  assign high_corr = (sample_count >= 7'(WARM_HALF)) &&
      (($signed(scc_reg) > thr_abs) || ($signed(scc_reg) < -thr_abs));

endmodule : scc_monitor
