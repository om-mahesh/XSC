// Zynq PS + AXI-Lite HIL CSRs + PicoRV32/XSC (official HIL path).
// PS UART1 (USB cable); PL UART unused for host. LED[0] = XSC high_corr.
`timescale 1ns / 1ps

module zynq_xsc_system_top (
    inout  wire [14:0] DDR_addr,
    inout  wire [ 2:0] DDR_ba,
    inout  wire        DDR_cas_n,
    inout  wire        DDR_ck_n,
    inout  wire        DDR_ck_p,
    inout  wire        DDR_cke,
    inout  wire        DDR_cs_n,
    inout  wire [ 3:0] DDR_dm,
    inout  wire [31:0] DDR_dq,
    inout  wire [ 3:0] DDR_dqs_n,
    inout  wire [ 3:0] DDR_dqs_p,
    inout  wire        DDR_odt,
    inout  wire        DDR_ras_n,
    inout  wire        DDR_reset_n,
    inout  wire        DDR_we_n,
    inout  wire        FIXED_IO_ddr_vrn,
    inout  wire        FIXED_IO_ddr_vrp,
    inout  wire [53:0] FIXED_IO_mio,
    inout  wire        FIXED_IO_ps_clk,
    inout  wire        FIXED_IO_ps_porb,
    inout  wire        FIXED_IO_ps_srstb,
    input  wire        rst_n,
    output wire [ 0:0] led
);

  localparam integer UART_DIV_50MHZ = 42;

  wire        pl_fclk;
  wire [ 0:0] led_rv;
  wire        uart_tx_nc;
  wire        uart_rx_nc;
  wire        hil_cpu_rst;

  // PS master -> HIL slave (names match xsc_ps_pl_wrapper after regenerate)
  wire [31:0] S_AXI_HIL_awaddr;
  wire [ 2:0] S_AXI_HIL_awprot;
  wire        S_AXI_HIL_awvalid;
  wire        S_AXI_HIL_awready;
  wire [31:0] S_AXI_HIL_wdata;
  wire [ 3:0] S_AXI_HIL_wstrb;
  wire        S_AXI_HIL_wvalid;
  wire        S_AXI_HIL_wready;
  wire [ 1:0] S_AXI_HIL_bresp;
  wire        S_AXI_HIL_bvalid;
  wire        S_AXI_HIL_bready;
  wire [31:0] S_AXI_HIL_araddr;
  wire [ 2:0] S_AXI_HIL_arprot;
  wire        S_AXI_HIL_arvalid;
  wire        S_AXI_HIL_arready;
  wire [31:0] S_AXI_HIL_rdata;
  wire [ 1:0] S_AXI_HIL_rresp;
  wire        S_AXI_HIL_rvalid;
  wire        S_AXI_HIL_rready;

  wire        hil_req;
  wire        hil_wr;
  wire [31:0] hil_addr;
  wire [31:0] hil_wdata;
  wire [ 3:0] hil_wstrb;
  wire [31:0] hil_rdata;
  wire        hil_ready;

  assign led = led_rv;

  xsc_ps_pl_wrapper u_ps (
      .DDR_addr(DDR_addr),
      .DDR_ba(DDR_ba),
      .DDR_cas_n(DDR_cas_n),
      .DDR_ck_n(DDR_ck_n),
      .DDR_ck_p(DDR_ck_p),
      .DDR_cke(DDR_cke),
      .DDR_cs_n(DDR_cs_n),
      .DDR_dm(DDR_dm),
      .DDR_dq(DDR_dq),
      .DDR_dqs_n(DDR_dqs_n),
      .DDR_dqs_p(DDR_dqs_p),
      .DDR_odt(DDR_odt),
      .DDR_ras_n(DDR_ras_n),
      .DDR_reset_n(DDR_reset_n),
      .DDR_we_n(DDR_we_n),
      .FIXED_IO_ddr_vrn(FIXED_IO_ddr_vrn),
      .FIXED_IO_ddr_vrp(FIXED_IO_ddr_vrp),
      .FIXED_IO_mio(FIXED_IO_mio),
      .FIXED_IO_ps_clk(FIXED_IO_ps_clk),
      .FIXED_IO_ps_porb(FIXED_IO_ps_porb),
      .FIXED_IO_ps_srstb(FIXED_IO_ps_srstb),
      .pl_fclk(pl_fclk),
      .S_AXI_HIL_awaddr(S_AXI_HIL_awaddr),
      .S_AXI_HIL_awprot(S_AXI_HIL_awprot),
      .S_AXI_HIL_awvalid(S_AXI_HIL_awvalid),
      .S_AXI_HIL_awready(S_AXI_HIL_awready),
      .S_AXI_HIL_wdata(S_AXI_HIL_wdata),
      .S_AXI_HIL_wstrb(S_AXI_HIL_wstrb),
      .S_AXI_HIL_wvalid(S_AXI_HIL_wvalid),
      .S_AXI_HIL_wready(S_AXI_HIL_wready),
      .S_AXI_HIL_bresp(S_AXI_HIL_bresp),
      .S_AXI_HIL_bvalid(S_AXI_HIL_bvalid),
      .S_AXI_HIL_bready(S_AXI_HIL_bready),
      .S_AXI_HIL_araddr(S_AXI_HIL_araddr),
      .S_AXI_HIL_arprot(S_AXI_HIL_arprot),
      .S_AXI_HIL_arvalid(S_AXI_HIL_arvalid),
      .S_AXI_HIL_arready(S_AXI_HIL_arready),
      .S_AXI_HIL_rdata(S_AXI_HIL_rdata),
      .S_AXI_HIL_rresp(S_AXI_HIL_rresp),
      .S_AXI_HIL_rvalid(S_AXI_HIL_rvalid),
      .S_AXI_HIL_rready(S_AXI_HIL_rready)
  );

  xsc_hil_csr_axil u_hil (
      .aclk(pl_fclk),
      .aresetn(rst_n),
      .s_axi_awaddr(S_AXI_HIL_awaddr),
      .s_axi_awprot(S_AXI_HIL_awprot),
      .s_axi_awvalid(S_AXI_HIL_awvalid),
      .s_axi_awready(S_AXI_HIL_awready),
      .s_axi_wdata(S_AXI_HIL_wdata),
      .s_axi_wstrb(S_AXI_HIL_wstrb),
      .s_axi_wvalid(S_AXI_HIL_wvalid),
      .s_axi_wready(S_AXI_HIL_wready),
      .s_axi_bresp(S_AXI_HIL_bresp),
      .s_axi_bvalid(S_AXI_HIL_bvalid),
      .s_axi_bready(S_AXI_HIL_bready),
      .s_axi_araddr(S_AXI_HIL_araddr),
      .s_axi_arprot(S_AXI_HIL_arprot),
      .s_axi_arvalid(S_AXI_HIL_arvalid),
      .s_axi_arready(S_AXI_HIL_arready),
      .s_axi_rdata(S_AXI_HIL_rdata),
      .s_axi_rresp(S_AXI_HIL_rresp),
      .s_axi_rvalid(S_AXI_HIL_rvalid),
      .s_axi_rready(S_AXI_HIL_rready),
      .pico_req    (hil_req),
      .pico_write  (hil_wr),
      .pico_addr   (hil_addr),
      .pico_wdata  (hil_wdata),
      .pico_wstrb  (hil_wstrb),
      .pico_rdata  (hil_rdata),
      .pico_ready  (hil_ready),
      .cpu_reset_req(hil_cpu_rst)
  );

  picorv32_top #(
      .UART_DEFAULT_DIV(UART_DIV_50MHZ)
  ) u_rv32 (
      .clk           (pl_fclk),
      .rst_n         (rst_n),
      .hil_cpu_reset (hil_cpu_rst),
      .uart_tx       (uart_tx_nc),
      .uart_rx       (uart_rx_nc),
      .led           (led_rv),
      .hil_pico_req  (hil_req),
      .hil_pico_write(hil_wr),
      .hil_pico_addr (hil_addr),
      .hil_pico_wdata(hil_wdata),
      .hil_pico_wstrb(hil_wstrb),
      .hil_pico_rdata(hil_rdata),
      .hil_pico_ready(hil_ready)
  );

  assign uart_rx_nc = 1'b1;

endmodule
