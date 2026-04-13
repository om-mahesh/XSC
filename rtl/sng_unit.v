// ============================================================================
// XSC SNG Unit — Stochastic Number Generator
// 16-bit Galois LFSR with 8 selectable tap permutations
// Generates 32-bit packed bitstream in 1 cycle (combinational unroll)
// ============================================================================

module sng_unit (
    input  wire        clk,
    input  wire        rst_n,

    // Control interface
    input  wire        start,       // Trigger SCGEN operation
    input  wire [15:0] seed,        // LFSR seed from rs1[15:0]
    input  wire [2:0]  perm_sel,    // Permutation index from rs2[2:0]

    // Output
    output reg  [31:0] bitstream,   // 32-bit packed stochastic output
    output reg         done         // Asserted for 1 cycle when output valid
);

    // ---- LFSR State ----
    reg [15:0] lfsr_state;

    // ---- Galois LFSR feedback polynomial ----
    // x^16 + x^14 + x^13 + x^11 + 1
    // Feedback taps at bits 15, 13, 12, 10 (zero-indexed)
    // Maximal length: period = 2^16 - 1 = 65535
    function [15:0] lfsr_step;
        input [15:0] state;
        reg feedback;
        begin
            feedback = state[0];  // LSB is the output/feedback bit
            lfsr_step = {1'b0, state[15:1]};  // Shift right
            if (feedback) begin
                lfsr_step = lfsr_step ^ 16'hB400;  // Taps: bits 15,13,12,10
            end
        end
    endfunction

    // ---- Permutation functions ----
    // Each permutation selects a different output bit from the LFSR state.
    // Based on Najafi et al. (2020): different tap selections yield
    // different SCC characteristics between generated streams.
    function [0:0] permuted_output;
        input [15:0] state;
        input [2:0]  perm;
        begin
            case (perm)
                3'd0: permuted_output = state[0];
                3'd1: permuted_output = state[3];
                3'd2: permuted_output = state[7];
                3'd3: permuted_output = state[11];
                3'd4: permuted_output = state[0] ^ state[5];
                3'd5: permuted_output = state[2] ^ state[9];
                3'd6: permuted_output = state[4] ^ state[13];
                3'd7: permuted_output = state[6] ^ state[15];
            endcase
        end
    endfunction

    // ---- Sequential 32-cycle Generation ----
    reg [4:0]  cycle_cnt;
    reg        busy;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bitstream  <= 32'd0;
            done       <= 1'b0;
            lfsr_state <= 16'h0001;
            cycle_cnt  <= 5'd0;
            busy       <= 1'b0;
        end else begin
            done <= 1'b0;
            
            if (start && !busy) begin
                // Initialize LFSR state
                lfsr_state <= (seed == 16'h0000) ? 16'h0001 : seed;
                cycle_cnt  <= 5'd0;
                busy       <= 1'b1;
                // Pre-calculate the first bit so it's ready sooner, though we can just wait 1 cycle.
                // We'll latch bits into the appropriate index sequentially.
                // Resetting bitstream is optional but good practice.
            end else if (busy) begin
                bitstream[cycle_cnt] <= permuted_output(lfsr_state, perm_sel);
                lfsr_state <= lfsr_step(lfsr_state);
                
                if (cycle_cnt == 5'd31) begin
                    busy <= 1'b0;
                    done <= 1'b1;
                end else begin
                    cycle_cnt <= cycle_cnt + 5'd1;
                end
            end
        end
    end

endmodule
