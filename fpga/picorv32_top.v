// ============================================================================
// PicoRV32 + XSC v2 wrapper for Digilent Zybo Z7-10 (xc7z010clg400-1) PL fabric
// ============================================================================
`timescale 1ns / 1ps

module picorv32_top #(
    parameter integer UART_DEFAULT_DIV = 26
) (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        hil_cpu_reset,
    output wire        uart_tx,
    input  wire        uart_rx,
    output wire [ 0:0] led,
    output wire        hil_pico_req,
    output wire        hil_pico_write,
    output wire [31:0] hil_pico_addr,
    output wire [31:0] hil_pico_wdata,
    output wire [ 3:0] hil_pico_wstrb,
    input  wire [31:0] hil_pico_rdata,
    input  wire        hil_pico_ready
);

  localparam integer MEM_WORDS = 16384;  // 64 KiB word-addressable

  wire        cpu_trap;
  wire        mem_valid;
  wire        mem_instr;
  wire        mem_ready;
  wire [31:0] mem_addr;
  wire [31:0] mem_wdata;
  wire [3:0]  mem_wstrb;
  wire [31:0] mem_rdata;

  wire        mem_la_read;
  wire        mem_la_write;
  wire [31:0] mem_la_addr;
  wire [31:0] mem_la_wdata;
  wire [3:0]  mem_la_wstrb;

  wire        resetn;
  reg  [7:0]  reset_cnt = 8'd0;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n)
      reset_cnt <= 8'd0;
    else if (!(&reset_cnt))
      reset_cnt <= reset_cnt + 8'd1;
  end
  wire resetn_cnt = &reset_cnt;
  assign resetn = resetn_cnt & ~hil_cpu_reset;

  wire        pcpi_valid;
  wire [31:0] pcpi_insn;
  wire [31:0] pcpi_rs1;
  wire [31:0] pcpi_rs2;
  wire        pcpi_wr;
  wire [31:0] pcpi_rd;
  wire        pcpi_wait;
  wire        pcpi_ready;

  picorv32 #(
      .COMPRESSED_ISA(1'b1),
      .ENABLE_COUNTERS(1'b1),
      .ENABLE_COUNTERS64(1'b1),
      .ENABLE_REGS_16_31(1'b1),
      .ENABLE_REGS_DUALPORT(1'b1),
      .ENABLE_PCPI(1'b1),
      .ENABLE_MUL(1'b1),
      .ENABLE_FAST_MUL(1'b0),
      .ENABLE_DIV(1'b1),
      .ENABLE_IRQ(1'b0),
      .STACKADDR(32'h00010000),
      .PROGADDR_RESET(32'h00000000)
  ) cpu (
      .clk           (clk),
      .resetn        (resetn),
      .trap          (cpu_trap),
      .mem_valid     (mem_valid),
      .mem_instr     (mem_instr),
      .mem_ready     (mem_ready),
      .mem_addr      (mem_addr),
      .mem_wdata     (mem_wdata),
      .mem_wstrb     (mem_wstrb),
      .mem_rdata     (mem_rdata),
      .mem_la_read   (mem_la_read),
      .mem_la_write  (mem_la_write),
      .mem_la_addr   (mem_la_addr),
      .mem_la_wdata  (mem_la_wdata),
      .mem_la_wstrb  (mem_la_wstrb),
      .pcpi_valid    (pcpi_valid),
      .pcpi_insn     (pcpi_insn),
      .pcpi_rs1      (pcpi_rs1),
      .pcpi_rs2      (pcpi_rs2),
      .pcpi_wr       (pcpi_wr),
      .pcpi_rd       (pcpi_rd),
      .pcpi_wait     (pcpi_wait),
      .pcpi_ready    (pcpi_ready)
  );

  wire signed [15:0] xsc_probe_scc;
  wire               xsc_probe_hi;

  assign led[0]  = xsc_probe_hi;

  xsc_top u_xsc (
      .clk         (clk),
      .rst_n       (resetn),
      .pcpi_valid  (pcpi_valid),
      .pcpi_insn   (pcpi_insn),
      .pcpi_rs1    (pcpi_rs1),
      .pcpi_rs2    (pcpi_rs2),
      .pcpi_wr     (pcpi_wr),
      .pcpi_rd     (pcpi_rd),
      .pcpi_wait   (pcpi_wait),
      .pcpi_ready  (pcpi_ready),
      .probe_scc   (xsc_probe_scc),
      .probe_high_corr(xsc_probe_hi)
  );

  // ---- 64 KiB BRAM (instruction + data) ---------------------------------
  reg [31:0] mem [0:MEM_WORDS-1];

  initial begin
    $readmemh("firmware.mem", mem);
  end

  reg [31:0] m_rd;
  reg        ram_sel;
  reg        uart_div_sel, uart_dat_sel;
  reg        hil_sel;
  wire       uart_dat_wait;
  wire [31:0] uart_div_do, uart_dat_do;

  always @* begin
    ram_sel      = mem_la_addr < (MEM_WORDS * 4);
    uart_div_sel = mem_la_addr == 32'h0200_0004;
    uart_dat_sel = mem_la_addr == 32'h0200_0008;
    hil_sel      = (mem_la_addr >= 32'h0400_0000) && (mem_la_addr < 32'h0400_0028);
  end

  assign hil_pico_req    = hil_sel && (mem_la_read || mem_la_write);
  assign hil_pico_write  = mem_la_write && hil_sel;
  assign hil_pico_addr   = mem_la_addr;
  assign hil_pico_wdata  = mem_la_wdata;
  assign hil_pico_wstrb = mem_la_wstrb;

  assign mem_ready = ram_sel || uart_div_sel || (uart_dat_sel && !uart_dat_wait) || (hil_sel && hil_pico_ready);
  assign mem_rdata = ram_sel ? m_rd : uart_div_sel ? uart_div_do : uart_dat_sel ? uart_dat_do
                     : hil_sel ? hil_pico_rdata : 32'h0;

  always @(posedge clk) begin
    m_rd <= mem[mem_la_addr[31:2]];
    if (mem_la_write && ram_sel) begin
      if (mem_la_wstrb[0]) mem[mem_la_addr[31:2]][7:0]   <= mem_la_wdata[7:0];
      if (mem_la_wstrb[1]) mem[mem_la_addr[31:2]][15:8]  <= mem_la_wdata[15:8];
      if (mem_la_wstrb[2]) mem[mem_la_addr[31:2]][23:16] <= mem_la_wdata[23:16];
      if (mem_la_wstrb[3]) mem[mem_la_addr[31:2]][31:24] <= mem_la_wdata[31:24];
    end
  end

  // 115200 baud: DEFAULT_DIV tuned for sys_clk period in xsc.xdc (62.5 MHz nominal)
  simpleuart #(
      .DEFAULT_DIV(UART_DEFAULT_DIV)
  ) uart (
      .clk          (clk),
      .resetn       (resetn),
      .ser_tx       (uart_tx),
      .ser_rx       (uart_rx),
      .reg_div_we   (uart_div_sel ? mem_la_wstrb : 4'b0),
      .reg_div_di   (mem_la_wdata),
      .reg_div_do   (uart_div_do),
      .reg_dat_we   (uart_dat_sel ? mem_la_wstrb[0] : 1'b0),
      .reg_dat_re   (uart_dat_sel && !(|mem_la_wstrb)),
      .reg_dat_di   (mem_la_wdata),
      .reg_dat_do   (uart_dat_do),
      .reg_dat_wait (uart_dat_wait)
  );

endmodule
