// XSC HIL: AXI4-Lite (PS) + PicoRV32 mem @ 0x0400_0000. Single clock.
`timescale 1ns / 1ps

module xsc_hil_csr_axil (
    input  wire        aclk,
    input  wire        aresetn,
    input  wire [31:0] s_axi_awaddr,
    input  wire [ 2:0] s_axi_awprot,
    input  wire        s_axi_awvalid,
    output wire        s_axi_awready,
    input  wire [31:0] s_axi_wdata,
    input  wire [ 3:0] s_axi_wstrb,
    input  wire        s_axi_wvalid,
    output wire        s_axi_wready,
    output wire [ 1:0] s_axi_bresp,
    output reg         s_axi_bvalid,
    input  wire        s_axi_bready,
    input  wire [31:0] s_axi_araddr,
    input  wire [ 2:0] s_axi_arprot,
    input  wire        s_axi_arvalid,
    output wire        s_axi_arready,
    output reg  [31:0] s_axi_rdata,
    output wire [ 1:0] s_axi_rresp,
    output reg         s_axi_rvalid,
    input  wire        s_axi_rready,
    input  wire        pico_req,
    input  wire        pico_write,
    input  wire [31:0] pico_addr,
    input  wire [31:0] pico_wdata,
    input  wire [ 3:0] pico_wstrb,
    output reg  [31:0] pico_rdata,
    output wire        pico_ready,
    output wire        cpu_reset_req
);

  reg [31:0] reg_ctrl;
  reg [31:0] reg_test_sel;
  reg [31:0] reg_arg0;
  reg [31:0] reg_arg1;
  reg [31:0] reg_arg2;
  reg [31:0] reg_status;
  reg [31:0] reg_test_id;
  reg [31:0] reg_r0;
  reg [31:0] reg_r1;
  reg [31:0] reg_r2;

  (* mark_debug = "true" *) wire [31:0] dbg_ctrl = reg_ctrl;
  (* mark_debug = "true" *) wire [31:0] dbg_status = reg_status;

  assign cpu_reset_req = reg_ctrl[0];
  assign s_axi_bresp   = 2'b00;
  assign s_axi_rresp   = 2'b00;
  assign pico_ready    = pico_req;

  wire [3:0] widx = s_axi_awaddr[5:2];
  wire [3:0] ridx = s_axi_araddr[5:2];
  wire [3:0] pidx = pico_addr[5:2];

  // ---- AXI write ----
  localparam WR_IDLE = 1'd0;
  localparam WR_BRESP = 1'd1;
  reg        wr_state;

  assign s_axi_awready = (wr_state == WR_IDLE) && !s_axi_bvalid;
  assign s_axi_wready  = s_axi_awready;

  wire        axi_w_fire = s_axi_awvalid && s_axi_wvalid && s_axi_awready && s_axi_wready;
  wire [31:0] axi_wdata = s_axi_wdata;

  // ---- AXI read ----
  assign s_axi_arready = !s_axi_rvalid;

  always @(posedge aclk) begin
    if (!aresetn) begin
      wr_state     <= WR_IDLE;
      s_axi_bvalid <= 1'b0;
      s_axi_rvalid <= 1'b0;
      s_axi_rdata  <= 32'h0;
      reg_ctrl     <= 32'h0;
      reg_test_sel <= 32'h0;
      reg_arg0     <= 32'h0;
      reg_arg1     <= 32'h0;
      reg_arg2     <= 32'h0;
      reg_status   <= 32'h0;
      reg_test_id  <= 32'h0;
      reg_r0       <= 32'h0;
      reg_r1       <= 32'h0;
      reg_r2       <= 32'h0;
    end else begin
      if (s_axi_bvalid && s_axi_bready) begin
        s_axi_bvalid <= 1'b0;
        wr_state     <= WR_IDLE;
      end

      if (axi_w_fire && wr_state == WR_IDLE) begin
        s_axi_bvalid <= 1'b1;
        wr_state     <= WR_BRESP;
        case (widx)
          4'd0: begin
            reg_ctrl <= axi_wdata & 32'h7;
            if (axi_wdata[2]) reg_status[1] <= 1'b0;
          end
          4'd1: reg_test_sel <= axi_wdata;
          4'd2: reg_arg0 <= axi_wdata;
          4'd3: reg_arg1 <= axi_wdata;
          4'd4: reg_arg2 <= axi_wdata;
          default: ;
        endcase
      end

      if (s_axi_rvalid && s_axi_rready) begin
        s_axi_rvalid <= 1'b0;
      end else if (s_axi_arvalid && s_axi_arready) begin
        s_axi_rvalid <= 1'b1;
        case (ridx)
          4'd0: s_axi_rdata <= reg_ctrl;
          4'd1: s_axi_rdata <= reg_test_sel;
          4'd2: s_axi_rdata <= reg_arg0;
          4'd3: s_axi_rdata <= reg_arg1;
          4'd4: s_axi_rdata <= reg_arg2;
          4'd5: s_axi_rdata <= reg_status;
          4'd6: s_axi_rdata <= reg_test_id;
          4'd7: s_axi_rdata <= reg_r0;
          4'd8: s_axi_rdata <= reg_r1;
          4'd9: s_axi_rdata <= reg_r2;
          default: s_axi_rdata <= 32'h0;
        endcase
      end

      if (pico_req && pico_write) begin
        case (pidx)
          4'd5: begin
            if (pico_wstrb[0]) reg_status[7:0] <= pico_wdata[7:0];
            if (pico_wstrb[1]) reg_status[15:8] <= pico_wdata[15:8];
            if (pico_wstrb[2]) reg_status[23:16] <= pico_wdata[23:16];
            if (pico_wstrb[3]) reg_status[31:24] <= pico_wdata[31:24];
          end
          4'd6: begin
            if (|pico_wstrb) reg_test_id <= pico_wdata;
          end
          4'd7: begin
            if (|pico_wstrb) reg_r0 <= pico_wdata;
          end
          4'd8: begin
            if (|pico_wstrb) reg_r1 <= pico_wdata;
          end
          4'd9: begin
            if (|pico_wstrb) reg_r2 <= pico_wdata;
          end
          default: ;
        endcase
      end
    end
  end

  always @* begin
    case (pidx)
      4'd0: pico_rdata = reg_ctrl;
      4'd1: pico_rdata = reg_test_sel;
      4'd2: pico_rdata = reg_arg0;
      4'd3: pico_rdata = reg_arg1;
      4'd4: pico_rdata = reg_arg2;
      4'd5: pico_rdata = reg_status;
      4'd6: pico_rdata = reg_test_id;
      4'd7: pico_rdata = reg_r0;
      4'd8: pico_rdata = reg_r1;
      4'd9: pico_rdata = reg_r2;
      default: pico_rdata = 32'h0;
    endcase
  end
endmodule
