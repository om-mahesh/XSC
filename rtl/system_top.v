`timescale 1ns / 1ps

module system_top (
    input  wire clk,      // 125 MHz Zybo PL clock
    input  wire reset_btn,// PL reset button (active high)
    
    // Zynq DDR (Fine-grained ports for Zybo Z7)
    inout wire [14:0] DDR_addr,
    inout wire [2:0]  DDR_ba,
    inout wire        DDR_cas_n,
    inout wire        DDR_ck_n,
    inout wire        DDR_ck_p,
    inout wire        DDR_cke,
    inout wire        DDR_cs_n,
    inout wire [3:0]  DDR_dm,
    inout wire [31:0] DDR_dq,
    inout wire [3:0]  DDR_dqs_n,
    inout wire [3:0]  DDR_dqs_p,
    inout wire        DDR_odt,
    inout wire        DDR_ras_n,
    inout wire        DDR_reset_n,
    inout wire        DDR_we_n,

    // Zynq FIXED_IO
    inout wire        FIXED_IO_ddr_vrn,
    inout wire        FIXED_IO_ddr_vrp,
    inout wire [53:0] FIXED_IO_mio,
    inout wire        FIXED_IO_ps_clk,
    inout wire        FIXED_IO_ps_porb,
    inout wire        FIXED_IO_ps_srstb,

    // Status LED (LD4 on Zybo Z7)
    output wire led_heartbeat
);

    // Clock and Reset
    wire ps_clk; // 100MHz from Zynq PS
    
    // Resets
    reg [3:0] reset_cnt = 4'b0;
    wire resetn = &reset_cnt;

    always @(posedge ps_clk) begin
        if (reset_btn)
            reset_cnt <= 0;
        else
            reset_cnt <= reset_cnt + !resetn;
    end

    // Heartbeat LED (Toggles at ~0.7Hz with 100MHz clock)
    reg [26:0] heartbeat_cnt;
    always @(posedge ps_clk) heartbeat_cnt <= heartbeat_cnt + 1;
    assign led_heartbeat = heartbeat_cnt[26];

    // PicoRV32 AXI Interface Ports
    wire        mem_axi_awvalid, mem_axi_awready;
    wire [31:0] mem_axi_awaddr;
    wire [2:0]  mem_axi_awprot;
    wire        mem_axi_wvalid, mem_axi_wready;
    wire [31:0] mem_axi_wdata;
    wire [3:0]  mem_axi_wstrb;
    wire        mem_axi_bvalid, mem_axi_bready;
    wire        mem_axi_arvalid, mem_axi_arready;
    wire [31:0] mem_axi_araddr;
    wire [2:0]  mem_axi_arprot;
    wire        mem_axi_rvalid, mem_axi_rready;
    wire [31:0] mem_axi_rdata;

    // PCPI Interface Ports
    wire pcpi_valid, pcpi_wr, pcpi_wait, pcpi_ready;
    wire [31:0] pcpi_insn, pcpi_rs1, pcpi_rs2, pcpi_rd;

    // AXI Interconnect / Address Decoder
    wire is_ps7_aw = (mem_axi_awaddr[31:28] == 4'hE);
    wire is_ps7_ar = (mem_axi_araddr[31:28] == 4'hE);
    wire is_mem_aw = !is_ps7_aw;
    wire is_mem_ar = !is_ps7_ar;
    
    // PS7 AXI signals (Connected to Zynq GP0 Slave via Interconnect)
    wire ps7_awready, ps7_wready, ps7_bvalid, ps7_arready, ps7_rvalid, ps7_rlast, ps7_wlast;
    wire [31:0] ps7_rdata;
    
    // Memory BRAM
    reg [31:0] memory [0:2047]; // 8 KB RAM
    initial begin
        $readmemh("firmware.hex", memory);
    end

    reg mem_bvalid, mem_rvalid;
    reg [31:0] mem_rdata;

    wire mem_awready = is_mem_aw && mem_axi_awvalid && mem_axi_wvalid && !mem_bvalid;
    wire mem_wready  = mem_awready;
    wire mem_arready = is_mem_ar && mem_axi_arvalid && !mem_rvalid;

    // Synchronous Logic (using PS-generated 100MHz clock)
    always @(posedge ps_clk) begin
        if (!resetn) begin
            mem_bvalid <= 0; mem_rvalid <= 0; mem_rdata <= 0;
        end else begin
            if (mem_awready) begin
                if (mem_axi_wstrb[0]) memory[mem_axi_awaddr[12:2]][7:0]   <= mem_axi_wdata[7:0];
                if (mem_axi_wstrb[1]) memory[mem_axi_awaddr[12:2]][15:8]  <= mem_axi_wdata[15:8];
                if (mem_axi_wstrb[2]) memory[mem_axi_awaddr[12:2]][23:16] <= mem_axi_wdata[23:16];
                if (mem_axi_wstrb[3]) memory[mem_axi_awaddr[12:2]][31:24] <= mem_axi_wdata[31:24];
                mem_bvalid <= 1;
            end else if (mem_axi_bready) mem_bvalid <= 0;
            
            if (mem_arready) begin
                mem_rdata <= memory[mem_axi_araddr[12:2]];
                mem_rvalid <= 1;
            end else if (mem_axi_rready) mem_rvalid <= 0;
        end
    end

    // Interconnect Muxes
    assign mem_axi_awready = is_ps7_aw ? ps7_awready : mem_awready;
    assign mem_axi_wready  = is_ps7_aw ? ps7_wready  : mem_wready;
    assign mem_axi_bvalid  = is_ps7_aw ? ps7_bvalid  : mem_bvalid;
    
    assign mem_axi_arready = is_ps7_ar ? ps7_arready : mem_arready;
    assign mem_axi_rvalid  = is_ps7_ar ? ps7_rvalid  : mem_rvalid;
    assign mem_axi_rdata   = is_ps7_ar ? ps7_rdata   : mem_rdata;

    // PicoRV32 AXI Master
    picorv32_axi #(
        .ENABLE_COUNTERS(1),
        .ENABLE_COUNTERS64(1),
        .ENABLE_PCPI(1),
        .COMPRESSED_ISA(1),
        .PROGADDR_RESET(32'h0000_0000)
    ) picorv32_core (
        .clk(ps_clk), .resetn(resetn),
        .mem_axi_awvalid(mem_axi_awvalid), .mem_axi_awready(mem_axi_awready),
        .mem_axi_awaddr(mem_axi_awaddr),  .mem_axi_awprot(mem_axi_awprot),
        .mem_axi_wvalid(mem_axi_wvalid),   .mem_axi_wready(mem_axi_wready),
        .mem_axi_wdata(mem_axi_wdata),    .mem_axi_wstrb(mem_axi_wstrb),
        .mem_axi_bvalid(mem_axi_bvalid),   .mem_axi_bready(mem_axi_bready),
        .mem_axi_arvalid(mem_axi_arvalid), .mem_axi_arready(mem_axi_arready),
        .mem_axi_araddr(mem_axi_araddr),  .mem_axi_arprot(mem_axi_arprot),
        .mem_axi_rvalid(mem_axi_rvalid),   .mem_axi_rready(mem_axi_rready),
        .mem_axi_rdata(mem_axi_rdata),
        .pcpi_valid(pcpi_valid), .pcpi_insn(pcpi_insn), .pcpi_rs1(pcpi_rs1), .pcpi_rs2(pcpi_rs2),
        .pcpi_wr(pcpi_wr), .pcpi_rd(pcpi_rd), .pcpi_wait(pcpi_wait), .pcpi_ready(pcpi_ready)
    );

    // XSC Coprocessor Wrapper
    xsc_pcpi_wrapper xsc_coprocessor (
        .clk(ps_clk), .rst_n(resetn),
        .pcpi_valid(pcpi_valid), .pcpi_insn(pcpi_insn), .pcpi_rs1(pcpi_rs1), .pcpi_rs2(pcpi_rs2),
        .pcpi_wr(pcpi_wr), .pcpi_rd(pcpi_rd), .pcpi_wait(pcpi_wait), .pcpi_ready(pcpi_ready)
    );

    // Zynq PS7 Bridge (USB-UART Access)
    zynq_bridge_wrapper ps7_bridge (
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
        
        .S_AXI_GP0_0_awaddr(mem_axi_awaddr),
        .S_AXI_GP0_0_awburst(2'b01),
        .S_AXI_GP0_0_awcache(4'b0011),
        .S_AXI_GP0_0_awlen(8'd0),
        .S_AXI_GP0_0_awlock(1'b0),
        .S_AXI_GP0_0_awprot(mem_axi_awprot),
        .S_AXI_GP0_0_awqos(4'd0),
        .S_AXI_GP0_0_awready(ps7_awready),
        .S_AXI_GP0_0_awregion(4'd0),
        .S_AXI_GP0_0_awsize(3'b010),
        .S_AXI_GP0_0_awvalid(is_ps7_aw && mem_axi_awvalid),
        .S_AXI_GP0_0_wdata(mem_axi_wdata),
        .S_AXI_GP0_0_wlast(1'b1),
        .S_AXI_GP0_0_wready(ps7_wready),
        .S_AXI_GP0_0_wstrb(mem_axi_wstrb),
        .S_AXI_GP0_0_wvalid(is_ps7_aw && mem_axi_wvalid),
        .S_AXI_GP0_0_bready(mem_axi_bready),
        .S_AXI_GP0_0_bresp(),
        .S_AXI_GP0_0_bvalid(ps7_bvalid),
        .S_AXI_GP0_0_araddr(mem_axi_araddr),
        .S_AXI_GP0_0_arburst(2'b01),
        .S_AXI_GP0_0_arcache(4'b0011),
        .S_AXI_GP0_0_arlen(8'd0),
        .S_AXI_GP0_0_arlock(1'b0),
        .S_AXI_GP0_0_arprot(mem_axi_arprot),
        .S_AXI_GP0_0_arqos(4'd0),
        .S_AXI_GP0_0_arready(ps7_arready),
        .S_AXI_GP0_0_arregion(4'd0),
        .S_AXI_GP0_0_arsize(3'b010),
        .S_AXI_GP0_0_arvalid(is_ps7_ar && mem_axi_arvalid),
        .S_AXI_GP0_0_rdata(ps7_rdata),
        .S_AXI_GP0_0_rlast(ps7_rlast),
        .S_AXI_GP0_0_rready(mem_axi_rready),
        .S_AXI_GP0_0_rresp(),
        .S_AXI_GP0_0_rvalid(ps7_rvalid),
        .ps_clk(ps_clk),
        .reset_btn(!reset_btn)
    );

endmodule
