`timescale 1ns / 1ps

// Simple AXI-Lite UART Transmitter for PicoRV32
module simpleuart #(
    parameter integer CLOCK_FREQ = 125_000_000,
    parameter integer BAUD_RATE  = 115200
) (
    input  wire        clk,
    input  wire        resetn,
    
    // AXI-Lite interface (Write only for TX)
    input  wire [31:0] s_axi_awaddr,
    input  wire        s_axi_awvalid,
    output wire        s_axi_awready,
    input  wire [31:0] s_axi_wdata,
    input  wire [3:0]  s_axi_wstrb,
    input  wire        s_axi_wvalid,
    output wire        s_axi_wready,
    output wire [1:0]  s_axi_bresp,
    output wire        s_axi_bvalid,
    input  wire        s_axi_bready,
    
    // Ignore read channels (always return 0)
    input  wire [31:0] s_axi_araddr,
    input  wire        s_axi_arvalid,
    output wire        s_axi_arready,
    output wire [31:0] s_axi_rdata,
    output wire [1:0]  s_axi_rresp,
    output wire        s_axi_rvalid,
    input  wire        s_axi_rready,

    output reg         tx
);

    localparam integer BIT_PERIOD = CLOCK_FREQ / BAUD_RATE;
    
    reg [31:0] clk_div;
    reg [9:0]  tx_shift;
    reg [3:0]  tx_bits_left;
    
    wire tx_busy = (tx_bits_left > 0);
    
    assign s_axi_awready = !tx_busy && s_axi_awvalid && s_axi_wvalid;
    assign s_axi_wready  = s_axi_awready;
    assign s_axi_bresp   = 2'b00;
    assign s_axi_bvalid  = s_axi_wready; // Fast response
    
    assign s_axi_arready = s_axi_arvalid;
    assign s_axi_rdata   = {31'd0, tx_busy};
    assign s_axi_rresp   = 2'b00;
    assign s_axi_rvalid  = s_axi_arvalid;

    always @(posedge clk) begin
        if (!resetn) begin
            tx <= 1'b1;
            tx_bits_left <= 0;
            tx_shift <= 0;
            clk_div <= 0;
        end else begin
            if (s_axi_awready) begin
                tx_shift <= {1'b1, s_axi_wdata[7:0], 1'b0}; // Stop bit, data, Start bit
                tx_bits_left <= 10;
                clk_div <= BIT_PERIOD;
            end else if (tx_busy) begin
                if (clk_div == 0) begin
                    tx <= tx_shift[0];
                    tx_shift <= {1'b1, tx_shift[9:1]};
                    tx_bits_left <= tx_bits_left - 1;
                    clk_div <= BIT_PERIOD;
                end else begin
                    clk_div <= clk_div - 1;
                end
            end
        end
    end

endmodule
