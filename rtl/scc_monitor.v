// ============================================================================
// XSC SCC Monitor — Online Stochastic Correlation Coefficient Estimator
// Sliding 64-sample window with division-free threshold comparison
// ============================================================================

module scc_monitor #(
    parameter WINDOW_SIZE = 64,      // Sliding window size (power of 2)
    parameter THRESHOLD   = 13       // |SCC| threshold × 128 (13/128 ≈ 0.1)
) (
    input  wire        clk,
    input  wire        rst_n,

    // Bitstream inputs (1 bit per cycle from each stream)
    input  wire        valid,        // New sample available
    input  wire        bit_a,        // Sample from stream A
    input  wire        bit_b,        // Sample from stream B

    // SCC output
    output reg  [7:0]  scc_estimate, // 8-bit signed SCC × 128
    output reg         high_corr     // |SCC| > threshold flag
);

    // ---- Exponential Moving Average (EMA) Trackers ----
    // We scale the counter by 64 (shift left by 6) to avoid quantization loss
    // S_new = S_old - (S_old >> 6) + (bit << 6)
    reg [12:0] S_a;
    reg [12:0] S_b;
    reg [12:0] S_ab;

    // ---- Extracted Window Population Counters (0..64) ----
    wire [6:0] cnt_a  = S_a[12:6];   // effectively S_a / 64
    wire [6:0] cnt_b  = S_b[12:6];
    wire [6:0] cnt_ab = S_ab[12:6];

    // ---- Sample counter ----
    reg [6:0] sample_count;  // counts up to 64, then stays at 64

    wire ab_in = bit_a & bit_b;

    // ---- EMA Update ----
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            S_a          <= 13'd0;
            S_b          <= 13'd0;
            S_ab         <= 13'd0;
            sample_count <= 7'd0;
        end else if (valid) begin
            if (sample_count < WINDOW_SIZE) begin
                sample_count <= sample_count + 7'd1;
            end
            
            // Scaled EMA update
            // Equivalent to: tracking a sliding window of N=64 stably
            S_a  <= S_a  - (S_a >> 6)  + {1'b0, bit_a, 6'd0};
            S_b  <= S_b  - (S_b >> 6)  + {1'b0, bit_b, 6'd0};
            S_ab <= S_ab - (S_ab >> 6) + {1'b0, ab_in, 6'd0};
        end
    end

    // ---- SCC Computation (division-free approximation) ----
    // SCC = (N·P_AB - P_A·P_B) / sqrt(P_A·(N-P_A)·P_B·(N-P_B))
    //
    // Instead of computing the full SCC, we use a threshold comparison:
    // |SCC| > T is equivalent to:
    //   (N·cnt_ab - cnt_a·cnt_b)^2 > T^2 · cnt_a·(N-cnt_a)·cnt_b·(N-cnt_b)
    //
    // This avoids division and square root entirely.
    //
    // For the 8-bit output, we approximate SCC as:
    //   scc_approx = 128 · (N·cnt_ab - cnt_a·cnt_b) / (N·N/4)
    // which is valid when both P_A and P_B are near 0.5

    // Numerator: N * cnt_ab - cnt_a * cnt_b
    wire signed [15:0] numerator;
    wire [13:0] n_times_ab;   // 64 * cnt_ab = cnt_ab << 6
    wire [13:0] pa_times_pb;  // cnt_a * cnt_b

    assign n_times_ab  = {cnt_ab, 6'b0};           // cnt_ab * 64
    assign pa_times_pb = cnt_a[6:0] * cnt_b[6:0];  // cnt_a * cnt_b

    assign numerator = $signed({1'b0, n_times_ab}) - $signed({1'b0, pa_times_pb});

    // Denominator approximation: assume P_A ≈ P_B ≈ 0.5 → denom ≈ N^2/4 = 1024
    // SCC ≈ numerator / 1024
    // SCC × 128 ≈ numerator / 8 ≈ numerator >>> 3
    wire signed [15:0] scc_raw = numerator >>> 3;  // Arithmetic right shift

    // Clamp to 8-bit signed range [-128, +127]
    wire signed [7:0] scc_clamped;
    assign scc_clamped = (scc_raw > 127)  ? 8'sd127 :
                         (scc_raw < -128) ? -8'sd128 :
                         scc_raw[7:0];

    // ---- Threshold comparison (division-free) ----
    // |numerator|^2 > THRESHOLD^2 * cnt_a * (64-cnt_a) * cnt_b * (64-cnt_b) / 128^2
    // Simplified: compare |scc_clamped| against THRESHOLD directly
    wire [7:0] abs_scc = scc_clamped[7] ? (~scc_clamped + 8'd1) : scc_clamped;

    // ---- Output registers ----
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            scc_estimate <= 8'd0;
            high_corr    <= 1'b0;
        end else begin
            if (sample_count >= 7'd32) begin  // Only output after half-window warm-up
                scc_estimate <= scc_clamped;
                high_corr    <= (abs_scc > THRESHOLD[7:0]);
            end else begin
                scc_estimate <= 8'd0;
                high_corr    <= 1'b0;
            end
        end
    end

endmodule
