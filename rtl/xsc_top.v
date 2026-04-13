// ============================================================================
// XSC System Top — PicoRV32 + XSC PCPI Co-Processor
// For simulation: includes behavioral memory (BRAM-style)
// For FPGA: swap memory with block RAM IP
// ============================================================================

module xsc_top #(
    parameter MEM_SIZE      = 16384,  // 16 KB memory (word-addressed)
    parameter FIRMWARE_FILE = "firmware.hex",
    parameter SCC_THRESHOLD = 13
) (
    input  wire clk,
    input  wire rst_n,

    // UART (optional, active on FPGA builds)
    output wire uart_tx,
    input  wire uart_rx
);

    // ---- PicoRV32 signals ----
    wire        mem_valid;
    wire        mem_instr;
    wire        mem_ready;
    wire [31:0] mem_addr;
    wire [31:0] mem_wdata;
    wire [3:0]  mem_wstrb;
    wire [31:0] mem_rdata;

    // ---- PCPI signals ----
    wire        pcpi_valid;
    wire [31:0] pcpi_insn;
    wire [31:0] pcpi_rs1;
    wire [31:0] pcpi_rs2;
    wire        pcpi_wr;
    wire [31:0] pcpi_rd;
    wire        pcpi_wait;
    wire        pcpi_ready;

    // ---- PicoRV32 Core ----
    picorv32 #(
        .ENABLE_PCPI     (1),
        .ENABLE_MUL      (1),
        .ENABLE_IRQ      (0),
        .STACKADDR       (MEM_SIZE * 4)
    ) u_cpu (
        .clk        (clk),
        .resetn     (rst_n),
        .trap       (),

        // Memory interface
        .mem_valid  (mem_valid),
        .mem_instr  (mem_instr),
        .mem_ready  (mem_ready),
        .mem_addr   (mem_addr),
        .mem_wdata  (mem_wdata),
        .mem_wstrb  (mem_wstrb),
        .mem_rdata  (mem_rdata),

        // Look-ahead interface (unused)
        .mem_la_read  (),
        .mem_la_write (),
        .mem_la_addr  (),
        .mem_la_wdata (),
        .mem_la_wstrb (),

        // PCPI interface
        .pcpi_valid (pcpi_valid),
        .pcpi_insn  (pcpi_insn),
        .pcpi_rs1   (pcpi_rs1),
        .pcpi_rs2   (pcpi_rs2),
        .pcpi_wr    (pcpi_wr),
        .pcpi_rd    (pcpi_rd),
        .pcpi_wait  (pcpi_wait),
        .pcpi_ready (pcpi_ready),

        // IRQ (unused)
        .irq        (32'd0),
        .eoi        (),

        // Trace (optional debug)
        .trace_valid (),
        .trace_data  ()
    );

    // ---- XSC Co-Processor ----
    xsc_pcpi_wrapper #(
        .SCC_THRESHOLD (SCC_THRESHOLD)
    ) u_xsc (
        .clk        (clk),
        .rst_n      (rst_n),
        .pcpi_valid (pcpi_valid),
        .pcpi_insn  (pcpi_insn),
        .pcpi_rs1   (pcpi_rs1),
        .pcpi_rs2   (pcpi_rs2),
        .pcpi_wr    (pcpi_wr),
        .pcpi_rd    (pcpi_rd),
        .pcpi_wait  (pcpi_wait),
        .pcpi_ready (pcpi_ready)
    );

    // ---- Behavioral Memory (for simulation) ----
    reg [31:0] memory [0:MEM_SIZE-1];

    // Load firmware if provided
    initial begin
        if (FIRMWARE_FILE != "") begin
            $readmemh(FIRMWARE_FILE, memory);
        end
    end

    // Memory read/write
    reg mem_ready_r;
    reg [31:0] mem_rdata_r;

    assign mem_ready = mem_ready_r;
    assign mem_rdata = mem_rdata_r;

    always @(posedge clk) begin
        if (!rst_n) begin
            mem_ready_r <= 1'b0;
            mem_rdata_r <= 32'd0;
        end else begin
            mem_ready_r <= 1'b0;
            if (mem_valid && !mem_ready_r) begin
                mem_ready_r <= 1'b1;
                if (mem_addr[31:2] < MEM_SIZE) begin
                    // Read
                    mem_rdata_r <= memory[mem_addr[31:2]];
                    // Write (byte-strobe)
                    if (mem_wstrb[0]) memory[mem_addr[31:2]][ 7: 0] <= mem_wdata[ 7: 0];
                    if (mem_wstrb[1]) memory[mem_addr[31:2]][15: 8] <= mem_wdata[15: 8];
                    if (mem_wstrb[2]) memory[mem_addr[31:2]][23:16] <= mem_wdata[23:16];
                    if (mem_wstrb[3]) memory[mem_addr[31:2]][31:24] <= mem_wdata[31:24];
                end else begin
                    // Memory-mapped I/O region (0x1000_0000+)
                    // UART TX: write to 0x10000000
                    if (mem_addr == 32'h10000000 && mem_wstrb != 4'b0000) begin
                        $write("%c", mem_wdata[7:0]);
                    end
                    mem_rdata_r <= 32'd0;
                end
            end
        end
    end

    // UART stub (active on FPGA — for simulation, use $write above)
    // Connect to internal signals to prevent Vivado from optimizing away the entire CPU
    assign uart_tx = mem_valid ^ pcpi_valid ^ mem_addr[2] ^ mem_rdata_r[0];

endmodule
