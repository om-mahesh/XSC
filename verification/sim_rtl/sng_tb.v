// SNG Unit - Pure Verilog version for iverilog
module sng_tb (
    input clk,
    input rst_n,
    input start,
    input [15:0] seed,
    input [2:0] perm_sel,
    output reg [31:0] bitstream,
    output reg valid
);

    reg [15:0] lfsr_state;
    reg [5:0] cycle_count;
    reg [31:0] bitstream_reg;
    reg running;
    reg [15:0] next_state;
    reg out_bit;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            lfsr_state <= 16'h0001;
            cycle_count <= 0;
            bitstream_reg <= 0;
            valid <= 0;
            running <= 0;
        end else begin
            valid <= 0;
            
            if (start && !running) begin
                lfsr_state <= (seed == 0) ? 16'h0001 : seed;
                cycle_count <= 0;
                bitstream_reg <= 0;
                running <= 1;
            end else if (running) begin
                // LFSR step: Galois configuration
                next_state = {lfsr_state[0], lfsr_state[15:1]};
                if (lfsr_state[0])
                    next_state = next_state ^ 16'hB400;
                lfsr_state <= next_state;
                
                // Permuted output
                case (perm_sel[2:0])
                    0: out_bit = lfsr_state[0];
                    1: out_bit = lfsr_state[3];
                    2: out_bit = lfsr_state[7];
                    3: out_bit = lfsr_state[11];
                    4: out_bit = lfsr_state[0] ^ lfsr_state[5];
                    5: out_bit = lfsr_state[2] ^ lfsr_state[9];
                    6: out_bit = lfsr_state[4] ^ lfsr_state[13];
                    7: out_bit = lfsr_state[6] ^ lfsr_state[15];
                    default: out_bit = 0;
                endcase
                
                bitstream_reg[cycle_count] <= out_bit;
                cycle_count <= cycle_count + 1;
                
                if (cycle_count == 31) begin
                    cycle_count <= 0;
                    running <= 0;
                    valid <= 1;
                end
            end
        end
    end

    always @(*) begin
        bitstream = bitstream_reg;
    end

endmodule

// Testbench
module testbench;
    reg clk, rst_n, start;
    reg [15:0] seed;
    reg [2:0] perm;
    wire [31:0] bitstream;
    wire valid;
    
    sng_tb dut (.clk(clk), .rst_n(rst_n), .start(start), .seed(seed), 
                .perm_sel(perm), .bitstream(bitstream), .valid(valid));
    
    initial begin
        clk = 0;
        forever #5 clk = ~clk;
    end
    
    initial begin
        rst_n = 0;
        start = 0;
        seed = 0;
        perm = 0;
        
        #20 rst_n = 1;
        #10 seed = 16'hDEAD;
        #5 start = 1;
        #10 start = 0;
        
        @(posedge valid);
        $display("Test 1 - Perm 0, Seed 0xDEAD: Output = 0x%08X", bitstream);
        
        #20 seed = 16'hBEEF;
        perm = 1;
        #5 start = 1;
        #10 start = 0;
        
        @(posedge valid);
        $display("Test 2 - Perm 1, Seed 0xBEEF: Output = 0x%08X", bitstream);
        
        #20 seed = 0;
        perm = 0;
        #5 start = 1;
        #10 start = 0;
        
        @(posedge valid);
        $display("Test 3 - Zero seed guard: Output = 0x%08X (should NOT be 0)", bitstream);
        
        #100 $finish;
    end
    
    initial begin
        $dumpfile("sng_tb.vcd");
        $dumpvars(0, testbench);
    end
endmodule
