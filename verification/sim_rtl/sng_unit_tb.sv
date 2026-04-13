// Mock SNG Unit for Testing
module sng_unit_tb (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        start,
    input  logic [15:0] seed,
    input  logic [2:0]  perm_sel,
    output logic [31:0] bitstream,
    output logic        valid
);

    localparam integer LFSR_WIDTH = 16;
    localparam logic [LFSR_WIDTH-1:0] LFSR_POLY = 16'hB400;

    logic [LFSR_WIDTH-1:0] lfsr_state;
    logic [5:0] cycle_count;
    logic [31:0] bitstream_reg;
    logic running;

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            lfsr_state <= 16'h0001;
            cycle_count <= 6'b0;
            bitstream_reg <= 32'h0;
            valid <= 1'b0;
            running <= 1'b0;
        end else begin
            valid <= 1'b0;
            
            if (start && !running) begin
                lfsr_state <= (seed == 0) ? 16'h0001 : seed;
                cycle_count <= 6'b0;
                bitstream_reg <= 32'h0;
                running <= 1'b1;
            end else if (running) begin
                // Shift LFSR
                logic feedback = lfsr_state[0];
                lfsr_state <= lfsr_state >> 1;
                if (feedback)
                    lfsr_state[LFSR_WIDTH-1] <= 1'b1 ^ lfsr_state[LFSR_WIDTH-2];
                
                // Get permuted output
                logic out_bit;
                case (perm_sel[2:0])
                    3'b000: out_bit = lfsr_state[0];
                    3'b001: out_bit = lfsr_state[3];
                    3'b010: out_bit = lfsr_state[7];
                    3'b011: out_bit = lfsr_state[11];
                    3'b100: out_bit = lfsr_state[0] ^ lfsr_state[5];
                    3'b101: out_bit = lfsr_state[2] ^ lfsr_state[9];
                    3'b110: out_bit = lfsr_state[4] ^ lfsr_state[13];
                    3'b111: out_bit = lfsr_state[6] ^ lfsr_state[15];
                endcase
                
                bitstream_reg[cycle_count] <= out_bit;
                cycle_count <= cycle_count + 1'b1;
                
                if (cycle_count == 6'd31) begin
                    bitstream_reg <= bitstream_reg;
                    cycle_count <= 6'b0;
                    running <= 1'b0;
                    valid <= 1'b1;
                end
            end
        end
    end

    assign bitstream = bitstream_reg;

endmodule
