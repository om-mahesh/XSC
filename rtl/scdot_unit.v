// ============================================================================
// XSC SCDOT Execution Unit — Stochastic Dot Product with Popcount
// AND multiplication + popcount tree + 16-bit accumulator
// SCC monitor feeding runs in background (non-blocking)
// ============================================================================

module scdot_unit (
    input  wire        clk,
    input  wire        rst_n,

    // Control interface
    input  wire        start_dot,    // Trigger SCDOT operation
    input  wire        start_acc,    // Trigger SCACC operation
    input  wire        clear_acc,    // Clear accumulator
    input  wire [31:0] bitstream_a,  // 32-bit packed stream A (for SCDOT)
    input  wire [31:0] bitstream_b,  // 32-bit packed stream B (for SCDOT)

    // SCC monitor interface (correlation feedback)
    input  wire        high_corr,    // SCC monitor says correlation is high

    // Outputs
    output reg  [31:0] result,       // Accumulated popcount result
    output reg         done,         // Asserted for 1 cycle when result valid
    output reg         stall_flag,   // Asserted if stall occurred due to high_corr

    // Bitstream outputs for SCC monitor feeding
    output wire        scc_valid,    // New pair available for SCC monitor
    output wire        scc_bit_a,    // Per-bit output for SCC (serialized)
    output wire        scc_bit_b     // Per-bit output for SCC (serialized)
);

    // ---- AND Product ----
    wire [31:0] and_product = bitstream_a & bitstream_b;

    // ---- 32-bit Popcount ----
    // Hierarchical nibble popcount
    function [2:0] popcount4;
        input [3:0] bits;
        begin
            popcount4 = {2'b0, bits[0]} + {2'b0, bits[1]} +
                        {2'b0, bits[2]} + {2'b0, bits[3]};
        end
    endfunction

    wire [2:0] pc0 = popcount4(and_product[3:0]);
    wire [2:0] pc1 = popcount4(and_product[7:4]);
    wire [2:0] pc2 = popcount4(and_product[11:8]);
    wire [2:0] pc3 = popcount4(and_product[15:12]);
    wire [2:0] pc4 = popcount4(and_product[19:16]);
    wire [2:0] pc5 = popcount4(and_product[23:20]);
    wire [2:0] pc6 = popcount4(and_product[27:24]);
    wire [2:0] pc7 = popcount4(and_product[31:28]);

    wire [5:0] total_popcount = {3'd0, pc0} + {3'd0, pc1} +
                                {3'd0, pc2} + {3'd0, pc3} +
                                {3'd0, pc4} + {3'd0, pc5} +
                                {3'd0, pc6} + {3'd0, pc7};

    // ---- Single-stream popcount (for SCACC) ----
    wire [2:0] sa0 = popcount4(bitstream_a[3:0]);
    wire [2:0] sa1 = popcount4(bitstream_a[7:4]);
    wire [2:0] sa2 = popcount4(bitstream_a[11:8]);
    wire [2:0] sa3 = popcount4(bitstream_a[15:12]);
    wire [2:0] sa4 = popcount4(bitstream_a[19:16]);
    wire [2:0] sa5 = popcount4(bitstream_a[23:20]);
    wire [2:0] sa6 = popcount4(bitstream_a[27:24]);
    wire [2:0] sa7 = popcount4(bitstream_a[31:28]);

    wire [5:0] single_popcount = {3'd0, sa0} + {3'd0, sa1} +
                                  {3'd0, sa2} + {3'd0, sa3} +
                                  {3'd0, sa4} + {3'd0, sa5} +
                                  {3'd0, sa6} + {3'd0, sa7};

    // ---- 16-bit Accumulator ----
    reg [15:0] accumulator;

    // ---- Main compute logic (combinational result, 1-cycle response) ----
    // The accumulate+result logic is separate from SCC feeding.
    // SCC feeding runs in the background and does NOT block new operations.

    reg stall_pending;  // Set when high_corr delays operation by 1 cycle

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            accumulator   <= 16'd0;
            result        <= 32'd0;
            done          <= 1'b0;
            stall_flag    <= 1'b0;
            stall_pending <= 1'b0;
        end else begin
            done       <= 1'b0;
            stall_flag <= 1'b0;

            if (clear_acc) begin
                accumulator <= 16'd0;
            end

            if (stall_pending) begin
                // Complete the stalled SCDOT operation
                stall_pending <= 1'b0;
                accumulator   <= accumulator + {10'd0, total_popcount};
                result        <= {16'd0, accumulator + {10'd0, total_popcount}};
                done          <= 1'b1;
            end else if (start_dot) begin
                if (high_corr) begin
                    // Stall 1 cycle due to high correlation
                    stall_pending <= 1'b1;
                    stall_flag    <= 1'b1;
                end else begin
                    accumulator <= accumulator + {10'd0, total_popcount};
                    result      <= {16'd0, accumulator + {10'd0, total_popcount}};
                    done        <= 1'b1;
                end
            end else if (start_acc) begin
                accumulator <= accumulator + {10'd0, single_popcount};
                result      <= {16'd0, accumulator + {10'd0, single_popcount}};
                done        <= 1'b1;
            end
        end
    end

    // ---- SCC Monitor Feeding (background, non-blocking) ----
    // Serializes 32-bit bitstream pairs for the SCC monitor over 32 cycles.
    // Runs independently of the main compute path.
    reg        scc_feeding;
    reg [31:0] scc_a_buf, scc_b_buf;
    reg [4:0]  bit_index;

    assign scc_valid = scc_feeding;
    assign scc_bit_a = scc_a_buf[bit_index];
    assign scc_bit_b = scc_b_buf[bit_index];

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            scc_feeding <= 1'b0;
            scc_a_buf   <= 32'd0;
            scc_b_buf   <= 32'd0;
            bit_index   <= 5'd0;
        end else begin
            if ((start_dot && !high_corr) || (stall_pending == 1'b0 && stall_flag)) begin
                // Start new SCC feeding session
                scc_a_buf   <= bitstream_a;
                scc_b_buf   <= bitstream_b;
                scc_feeding <= 1'b1;
                bit_index   <= 5'd0;
            end else if (scc_feeding) begin
                if (bit_index < 5'd31) begin
                    bit_index <= bit_index + 5'd1;
                end else begin
                    scc_feeding <= 1'b0;
                end
            end
        end
    end

endmodule
