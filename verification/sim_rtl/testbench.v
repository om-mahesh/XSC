// Simple Cocotb Wrapper
module top(
    input clk,
    input rst_n
);

    logic start;
    logic [15:0] seed;
    logic [2:0] perm_sel;
    logic [31:0] bitstream;
    logic valid;

    sng_unit_tb uut (
        .clk(clk),
        .rst_n(rst_n),
        .start(start),
        .seed(seed),
        .perm_sel(perm_sel),
        .bitstream(bitstream),
        .valid(valid)
    );

endmodule
