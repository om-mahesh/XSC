// PL-only Zybo: ties HIL Pico port off (official tests use Zynq + zynq_xsc_system_top).
`timescale 1ns / 1ps

module picorv32_zybo_pl_top (
    input  wire        clk,
    input  wire        rst_n,
    output wire        uart_tx,
    input  wire        uart_rx,
    output wire [ 0:0] led
);
  wire        hil_req;
  wire        hil_wr;
  wire [31:0] hil_addr;
  wire [31:0] hil_wdata;
  wire [ 3:0] hil_wstrb;
  wire [31:0] hil_rdata;
  wire        hil_ready;

  assign hil_rdata = 32'h0;
  assign hil_ready = 1'b1;

  picorv32_top #(
      .UART_DEFAULT_DIV(26)
  ) u_core (
      .clk           (clk),
      .rst_n         (rst_n),
      .hil_cpu_reset (1'b0),
      .uart_tx       (uart_tx),
      .uart_rx       (uart_rx),
      .led           (led),
      .hil_pico_req  (hil_req),
      .hil_pico_write(hil_wr),
      .hil_pico_addr (hil_addr),
      .hil_pico_wdata(hil_wdata),
      .hil_pico_wstrb(hil_wstrb),
      .hil_pico_rdata(hil_rdata),
      .hil_pico_ready(hil_ready)
  );
endmodule
