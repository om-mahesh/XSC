`timescale 1ns/1ps
module picorv32_xsc_top (
    input  wire clk125,
    input  wire rst_btn,
    output wire uart_tx,
    input  wire uart_rx,
    output wire [3:0] led
);

// Clock divider: 125 MHz -> 50 MHz for PicoRV32
reg [1:0] clk_div = 0;
reg clk50 = 0;
always @(posedge clk125) begin
    clk_div <= clk_div + 1;
    if (clk_div == 1) clk50 <= ~clk50;
end

// Reset synchroniser
reg [3:0] rst_sync = 4'hF;
always @(posedge clk50)
    rst_sync <= {rst_sync[2:0], ~rst_btn};
wire rst_n = rst_sync[3];

// PicoRV32 signals
wire        mem_valid, mem_instr, mem_ready;
wire [31:0] mem_addr, mem_wdata, mem_rdata;
wire [3:0]  mem_wstrb;
wire        pcpi_valid, pcpi_wr, pcpi_ready, pcpi_wait;
wire [31:0] pcpi_insn, pcpi_rs1, pcpi_rs2, pcpi_rd;

// 64KB BRAM memory
reg [31:0] bram [0:16383];
initial $readmemh("firmware.hex", bram);
reg mem_ready_r;
reg [31:0] mem_rdata_r;
always @(posedge clk50) begin
    mem_ready_r <= 0;
    if (mem_valid && !mem_ready) begin
        if (mem_wstrb) begin
            if (mem_wstrb[0]) bram[mem_addr[15:2]][7:0]   <= mem_wdata[7:0];
            if (mem_wstrb[1]) bram[mem_addr[15:2]][15:8]  <= mem_wdata[15:8];
            if (mem_wstrb[2]) bram[mem_addr[15:2]][23:16] <= mem_wdata[23:16];
            if (mem_wstrb[3]) bram[mem_addr[15:2]][31:24] <= mem_wdata[31:24];
        end else begin
            mem_rdata_r <= bram[mem_addr[15:2]];
        end
        mem_ready_r <= 1;
    end
end
assign mem_ready = mem_ready_r;
assign mem_rdata = mem_rdata_r;

// UART registers (memory-mapped at 0x10000000)
reg [7:0] uart_tx_data;
reg uart_tx_valid = 0;
wire uart_tx_ready;
wire uart_mem = (mem_addr == 32'h10000000);
always @(posedge clk50) begin
    if (mem_valid && mem_wstrb && uart_mem) begin
        uart_tx_data  <= mem_wdata[7:0];
        uart_tx_valid <= 1;
    end
    if (uart_tx_ready) uart_tx_valid <= 0;
end

// Simple UART TX (115200 baud at 50 MHz = 434 cycles)
reg [8:0]  uart_shift = 9'h1FF;
reg [9:0]  uart_count = 0;
reg [3:0]  uart_bits  = 0;
assign uart_tx = uart_shift[0];
assign uart_tx_ready = (uart_bits == 0 && uart_count == 0);
always @(posedge clk50) begin
    if (uart_count != 0) begin
        uart_count <= uart_count - 1;
    end else if (uart_bits != 0) begin
        uart_shift <= {1'b1, uart_shift[8:1]};
        uart_bits  <= uart_bits - 1;
        uart_count <= 433;
    end else if (uart_tx_valid) begin
        uart_shift <= {uart_tx_data, 1'b0};
        uart_bits  <= 10;
        uart_count <= 433;
    end
end

// PicoRV32 instance
picorv32 #(
    .ENABLE_COUNTERS(1),
    .ENABLE_REGS_DUALPORT(1),
    .PROGADDR_RESET(32'h0),
    .STACKADDR(32'h0000FF00)
) cpu (
    .clk(clk50), .resetn(rst_n),
    .mem_valid(mem_valid), .mem_instr(mem_instr),
    .mem_ready(mem_ready), .mem_addr(mem_addr),
    .mem_wdata(mem_wdata), .mem_rdata(mem_rdata),
    .mem_wstrb(mem_wstrb),
    .pcpi_valid(pcpi_valid), .pcpi_insn(pcpi_insn),
    .pcpi_rs1(pcpi_rs1), .pcpi_rs2(pcpi_rs2),
    .pcpi_wr(pcpi_wr), .pcpi_rd(pcpi_rd),
    .pcpi_wait(pcpi_wait), .pcpi_ready(pcpi_ready)
);

// XSC co-processor (tie off probe outputs; drive LED from high_corr)
wire signed [15:0] xsc_probe_scc;
wire               xsc_probe_high_corr;
wire               xsc_high_corr;
xsc_top xsc (
    .clk(clk50), .rst_n(rst_n),
    .pcpi_valid(pcpi_valid), .pcpi_insn(pcpi_insn),
    .pcpi_rs1(pcpi_rs1), .pcpi_rs2(pcpi_rs2),
    .pcpi_wr(pcpi_wr), .pcpi_rd(pcpi_rd),
    .pcpi_wait(pcpi_wait), .pcpi_ready(pcpi_ready),
    .probe_scc(xsc_probe_scc),
    .probe_high_corr(xsc_probe_high_corr),
    .high_corr(xsc_high_corr)
);

// LED: show high_corr and top 3 bits of SCC
assign led[0] = xsc_high_corr;
assign led[3:1] = 3'b0;

endmodule
