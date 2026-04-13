// PicoRV32 SoC top with XSC co-processor hardened as macro (xsc_top) for OpenLane top-level flow.
// Memory is synthesizable behavioral RAM (ASIC will map to latch/array — sufficient for integration trial).

// ASIC note: Large behavioral `memory` infers one flip-flop per bit and can exceed 500k cells.
// Use an SRAM macro (or increase MEM_SIZE only in simulation) for production silicon.
module picorv32_xsc_top #(
    parameter MEM_SIZE      = 128,
    parameter FIRMWARE_FILE = "",
    parameter SCC_THRESHOLD = 13,
    parameter HIDDEN_POLICY = 0
) (
    input  wire clk,
    input  wire rst_n,
    output wire uart_tx,
    input  wire uart_rx
);

    wire        mem_valid;
    wire        mem_instr;
    wire        mem_ready;
    wire [31:0] mem_addr;
    wire [31:0] mem_wdata;
    wire [ 3:0] mem_wstrb;
    wire [31:0] mem_rdata;

    wire        pcpi_valid;
    wire [31:0] pcpi_insn;
    wire [31:0] pcpi_rs1;
    wire [31:0] pcpi_rs2;
    wire        pcpi_wr;
    wire [31:0] pcpi_rd;
    wire        pcpi_wait;
    wire        pcpi_ready;

    picorv32 #(
        .ENABLE_PCPI     (1),
        .ENABLE_MUL      (1),
        .ENABLE_IRQ      (0),
        .STACKADDR       (MEM_SIZE * 4)
    ) u_cpu (
        .clk        (clk),
        .resetn     (rst_n),
        .trap       (),
        .mem_valid  (mem_valid),
        .mem_instr  (mem_instr),
        .mem_ready  (mem_ready),
        .mem_addr   (mem_addr),
        .mem_wdata  (mem_wdata),
        .mem_wstrb  (mem_wstrb),
        .mem_rdata  (mem_rdata),
        .mem_la_read  (),
        .mem_la_write (),
        .mem_la_addr  (),
        .mem_la_wdata (),
        .mem_la_wstrb (),
        .pcpi_valid (pcpi_valid),
        .pcpi_insn  (pcpi_insn),
        .pcpi_rs1   (pcpi_rs1),
        .pcpi_rs2   (pcpi_rs2),
        .pcpi_wr    (pcpi_wr),
        .pcpi_rd    (pcpi_rd),
        .pcpi_wait  (pcpi_wait),
        .pcpi_ready (pcpi_ready),
        .irq        (32'd0),
        .eoi        (),
        .trace_valid (),
        .trace_data  ()
    );

    wire signed [15:0] xsc_probe_scc;
    wire               xsc_probe_high_corr;
    wire               xsc_high_corr;

    // Target-aligned lightweight counters (memory mapped at 0x2000_0000..)
    reg [31:0] ctr_cycles;
    reg [31:0] ctr_pcpi_commits;
    reg [31:0] ctr_scgen;
    reg [31:0] ctr_scdot;
    reg [31:0] ctr_scrd;
    reg [31:0] ctr_scwt;
    reg [31:0] ctr_pcpi_wait_cycles;
    reg [31:0] ctr_high_corr_cycles;

    wire [6:0] dec_opcode = pcpi_insn[6:0];
    wire [2:0] dec_funct3 = pcpi_insn[14:12];
    wire dec_custom0 = (dec_opcode == 7'b0001011);
    wire dec_custom1 = (dec_opcode == 7'b0101011);
    wire dec_scgen = dec_custom0 && (dec_funct3 == 3'b000);
    wire dec_scdot = dec_custom1 && (dec_funct3 == 3'b001);
    wire dec_scrd  = dec_custom0 && (dec_funct3 == 3'b010);
    wire dec_scwt  = dec_custom0 && (dec_funct3 == 3'b011);

    xsc_top #(
        .HIDDEN_POLICY(HIDDEN_POLICY)
    ) u_xsc (
        .clk             (clk),
        .rst_n           (rst_n),
        .pcpi_valid      (pcpi_valid),
        .pcpi_insn       (pcpi_insn),
        .pcpi_rs1        (pcpi_rs1),
        .pcpi_rs2        (pcpi_rs2),
        .pcpi_wr         (pcpi_wr),
        .pcpi_rd         (pcpi_rd),
        .pcpi_wait       (pcpi_wait),
        .pcpi_ready      (pcpi_ready),
        .probe_scc       (xsc_probe_scc),
        .probe_high_corr (xsc_probe_high_corr),
        .high_corr       (xsc_high_corr)
    );

    reg [31:0] memory [0:MEM_SIZE-1];

    initial begin
        if (FIRMWARE_FILE != "") begin
            $readmemh(FIRMWARE_FILE, memory);
        end
    end

    reg mem_ready_r;
    reg [31:0] mem_rdata_r;

    assign mem_ready = mem_ready_r;
    assign mem_rdata = mem_rdata_r;

    always @(posedge clk) begin
        if (!rst_n) begin
            mem_ready_r <= 1'b0;
            mem_rdata_r <= 32'd0;
            ctr_cycles <= 32'd0;
            ctr_pcpi_commits <= 32'd0;
            ctr_scgen <= 32'd0;
            ctr_scdot <= 32'd0;
            ctr_scrd <= 32'd0;
            ctr_scwt <= 32'd0;
            ctr_pcpi_wait_cycles <= 32'd0;
            ctr_high_corr_cycles <= 32'd0;
        end else begin
            mem_ready_r <= 1'b0;
            ctr_cycles <= ctr_cycles + 32'd1;
            if (pcpi_wait) ctr_pcpi_wait_cycles <= ctr_pcpi_wait_cycles + 32'd1;
            if (xsc_high_corr) ctr_high_corr_cycles <= ctr_high_corr_cycles + 32'd1;

            if (pcpi_valid && pcpi_ready) begin
                ctr_pcpi_commits <= ctr_pcpi_commits + 32'd1;
                if (dec_scgen) ctr_scgen <= ctr_scgen + 32'd1;
                if (dec_scdot) ctr_scdot <= ctr_scdot + 32'd1;
                if (dec_scrd)  ctr_scrd  <= ctr_scrd + 32'd1;
                if (dec_scwt)  ctr_scwt  <= ctr_scwt + 32'd1;
            end

            if (mem_valid && !mem_ready_r) begin
                mem_ready_r <= 1'b1;
                if (mem_addr[31:2] < MEM_SIZE) begin
                    mem_rdata_r <= memory[mem_addr[31:2]];
                    if (mem_wstrb[0]) memory[mem_addr[31:2]][ 7: 0] <= mem_wdata[ 7: 0];
                    if (mem_wstrb[1]) memory[mem_addr[31:2]][15: 8] <= mem_wdata[15: 8];
                    if (mem_wstrb[2]) memory[mem_addr[31:2]][23:16] <= mem_wdata[23:16];
                    if (mem_wstrb[3]) memory[mem_addr[31:2]][31:24] <= mem_wdata[31:24];
                end else begin
                    if (mem_addr == 32'h10000000 && mem_wstrb != 4'b0000) begin
                        $write("%c", mem_wdata[7:0]);
                    end
                    // Counter map for target-aligned measurements.
                    case (mem_addr)
                        32'h20000000: mem_rdata_r <= ctr_cycles;
                        32'h20000004: mem_rdata_r <= ctr_pcpi_commits;
                        32'h20000008: mem_rdata_r <= ctr_scgen;
                        32'h2000000C: mem_rdata_r <= ctr_scdot;
                        32'h20000010: mem_rdata_r <= ctr_scrd;
                        32'h20000014: mem_rdata_r <= ctr_scwt;
                        32'h20000018: mem_rdata_r <= ctr_pcpi_wait_cycles;
                        32'h2000001C: mem_rdata_r <= ctr_high_corr_cycles;
                        default: mem_rdata_r <= 32'd0;
                    endcase

                    if (mem_addr == 32'h20000020 && mem_wstrb != 4'b0000) begin
                        ctr_cycles <= 32'd0;
                        ctr_pcpi_commits <= 32'd0;
                        ctr_scgen <= 32'd0;
                        ctr_scdot <= 32'd0;
                        ctr_scrd <= 32'd0;
                        ctr_scwt <= 32'd0;
                        ctr_pcpi_wait_cycles <= 32'd0;
                        ctr_high_corr_cycles <= 32'd0;
                    end
                end
            end
        end
    end

    assign uart_tx = mem_valid ^ pcpi_valid ^ mem_addr[2] ^ mem_rdata_r[0] ^ uart_rx;

endmodule
