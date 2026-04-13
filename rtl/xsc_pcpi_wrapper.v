// ============================================================================
// XSC PicoRV32 PCPI Wrapper
// Decodes XSC instructions and routes to SNG, SCC Monitor, SCDOT sub-blocks
// Follows the same PCPI handshake pattern as RV-DCX (rvdcx_pcpi_wrapper.v)
// ============================================================================

module xsc_pcpi_wrapper #(
    parameter XLEN          = 32,
    parameter SCC_THRESHOLD = 13    // |SCC| threshold (13/128 ≈ 0.1)
) (
    input  wire        clk,
    input  wire        rst_n,

    // PicoRV32 PCPI Interface
    input  wire        pcpi_valid,
    input  wire [31:0] pcpi_insn,
    input  wire [31:0] pcpi_rs1,
    input  wire [31:0] pcpi_rs2,
    output reg         pcpi_wr,
    output reg  [31:0] pcpi_rd,
    output reg         pcpi_wait,
    output reg         pcpi_ready
);

    // ---- Instruction decode ----
    wire [6:0] opcode = pcpi_insn[6:0];
    wire [2:0] funct3 = pcpi_insn[14:12];
    wire [6:0] funct7 = pcpi_insn[31:25];

    // Detect XSC instructions
    wire is_custom0 = (opcode == 7'b0001011);   // custom-0 = 0x0B
    wire is_custom1 = (opcode == 7'b0101011);   // custom-1 = 0x2B

    // Decode specific instructions
    wire is_scgen = is_custom0 && (funct3 == 3'b000) && (funct7 == 7'b0000000);  // SCGEN
    wire is_scdot = is_custom1 && (funct3 == 3'b001) && (funct7 == 7'b0000000);  // SCDOT
    wire is_scacc = is_custom0 && (funct3 == 3'b001) && (funct7 == 7'b0000000);  // SCACC
    wire is_scrd  = is_custom0 && (funct3 == 3'b010) && (funct7 == 7'b0000000);  // SCRD

    wire is_xsc = is_scgen || is_scdot || is_scacc || is_scrd;

    // ---- State Machine ----
    reg [2:0] state;
    localparam S_IDLE  = 3'd0;
    localparam S_SCGEN = 3'd1;
    localparam S_SCDOT = 3'd2;
    localparam S_SCACC = 3'd3;
    localparam S_SCRD  = 3'd4;
    localparam S_DONE  = 3'd5;
    localparam S_WAIT  = 3'd6;  // Extra wait state for multi-cycle SCDOT

    // ---- SNG Unit signals ----
    wire        sng_start;
    wire [15:0] sng_seed;
    wire [2:0]  sng_perm;
    wire [31:0] sng_bitstream;
    wire        sng_done;

    reg         sng_start_r;
    assign sng_start = sng_start_r;
    assign sng_seed  = pcpi_rs1[15:0];
    assign sng_perm  = pcpi_rs2[2:0];

    // ---- SCC Monitor signals ----
    wire        scc_valid;
    wire        scc_bit_a;
    wire        scc_bit_b;
    wire [7:0]  scc_estimate;
    wire        high_corr;

    // ---- SCDOT Unit signals ----
    reg         dot_start;
    reg         acc_start;
    reg         acc_clear;
    wire [31:0] dot_result;
    wire        dot_done;
    wire        dot_stall;
    wire        dot_scc_valid;
    wire        dot_scc_bit_a;
    wire        dot_scc_bit_b;

    // ---- Sub-block instances ----

    sng_unit u_sng (
        .clk       (clk),
        .rst_n     (rst_n),
        .start     (sng_start),
        .seed      (sng_seed),
        .perm_sel  (sng_perm),
        .bitstream (sng_bitstream),
        .done      (sng_done)
    );

    scc_monitor #(
        .THRESHOLD (SCC_THRESHOLD)
    ) u_scc (
        .clk          (clk),
        .rst_n        (rst_n),
        .valid        (dot_scc_valid),
        .bit_a        (dot_scc_bit_a),
        .bit_b        (dot_scc_bit_b),
        .scc_estimate (scc_estimate),
        .high_corr    (high_corr)
    );

    scdot_unit u_scdot (
        .clk         (clk),
        .rst_n       (rst_n),
        .start_dot   (dot_start),
        .start_acc   (acc_start),
        .clear_acc   (acc_clear),
        .bitstream_a (pcpi_rs1),
        .bitstream_b (pcpi_rs2),
        .high_corr   (high_corr),
        .result      (dot_result),
        .done        (dot_done),
        .stall_flag  (dot_stall),
        .scc_valid   (dot_scc_valid),
        .scc_bit_a   (dot_scc_bit_a),
        .scc_bit_b   (dot_scc_bit_b)
    );

    // ---- SCDOT wait counter (for multi-cycle operation) ----
    reg [2:0] wait_count;

    // ---- Main State Machine ----
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state       <= S_IDLE;
            pcpi_wr     <= 1'b0;
            pcpi_rd     <= 32'd0;
            pcpi_wait   <= 1'b0;
            pcpi_ready  <= 1'b0;
            sng_start_r <= 1'b0;
            dot_start   <= 1'b0;
            acc_start   <= 1'b0;
            acc_clear   <= 1'b0;
            wait_count  <= 3'd0;
        end else begin
            // Default: de-assert one-shot signals
            sng_start_r <= 1'b0;
            dot_start   <= 1'b0;
            acc_start   <= 1'b0;
            acc_clear   <= 1'b0;

            case (state)
                S_IDLE: begin
                    pcpi_wr    <= 1'b0;
                    pcpi_ready <= 1'b0;
                    pcpi_wait  <= 1'b0;

                    if (pcpi_valid && is_xsc) begin
                        if (is_scgen) begin
                            sng_start_r <= 1'b1;
                            pcpi_wait   <= 1'b1;
                            state       <= S_SCGEN;
                        end else if (is_scdot) begin
                            dot_start   <= 1'b1;
                            pcpi_wait   <= 1'b1;
                            wait_count  <= 3'd0;
                            state       <= S_SCDOT;
                        end else if (is_scacc) begin
                            acc_start   <= 1'b1;
                            pcpi_wait   <= 1'b1;
                            state       <= S_SCACC;
                        end else if (is_scrd) begin
                            // SCRD: single cycle, read SCC register
                            pcpi_rd    <= {24'd0, scc_estimate};
                            pcpi_wr    <= 1'b1;
                            pcpi_ready <= 1'b1;
                            pcpi_wait  <= 1'b0;
                            state      <= S_DONE;
                        end
                    end
                end

                S_SCGEN: begin
                    if (sng_done) begin
                        pcpi_rd    <= sng_bitstream;
                        pcpi_wr    <= 1'b1;
                        pcpi_ready <= 1'b1;
                        pcpi_wait  <= 1'b0;
                        state      <= S_DONE;
                    end
                end

                S_SCDOT: begin
                    if (dot_done) begin
                        pcpi_rd    <= dot_result;
                        pcpi_wr    <= 1'b1;
                        pcpi_ready <= 1'b1;
                        pcpi_wait  <= 1'b0;
                        state      <= S_DONE;
                    end else if (dot_stall) begin
                        // Stall due to high correlation — wait 1 extra cycle
                        state <= S_WAIT;
                    end else begin
                        // Timeout safety (should not exceed 4 cycles)
                        wait_count <= wait_count + 3'd1;
                        if (wait_count >= 3'd4) begin
                            pcpi_rd    <= dot_result;
                            pcpi_wr    <= 1'b1;
                            pcpi_ready <= 1'b1;
                            pcpi_wait  <= 1'b0;
                            state      <= S_DONE;
                        end
                    end
                end

                S_WAIT: begin
                    // Extra cycle after stall — SCDOT unit will complete
                    if (dot_done) begin
                        pcpi_rd    <= dot_result;
                        pcpi_wr    <= 1'b1;
                        pcpi_ready <= 1'b1;
                        pcpi_wait  <= 1'b0;
                        state      <= S_DONE;
                    end
                end

                S_SCACC: begin
                    if (dot_done) begin
                        pcpi_rd    <= dot_result;
                        pcpi_wr    <= 1'b1;
                        pcpi_ready <= 1'b1;
                        pcpi_wait  <= 1'b0;
                        state      <= S_DONE;
                    end
                end

                S_DONE: begin
                    pcpi_wr    <= 1'b0;
                    pcpi_ready <= 1'b0;
                    state      <= S_IDLE;
                end

                default: state <= S_IDLE;
            endcase
        end
    end

endmodule
