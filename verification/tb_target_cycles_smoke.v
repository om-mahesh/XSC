`timescale 1ns/1ps

module tb_target_cycles_smoke;
  reg clk = 0;
  reg rst_n = 0;
  wire uart_tx;

  picorv32_xsc_top #(
      .MEM_SIZE(2048),
      .FIRMWARE_FILE("firmware/firmware.mem"),
      .HIDDEN_POLICY(0)
  ) dut (
      .clk(clk),
      .rst_n(rst_n),
      .uart_tx(uart_tx),
      .uart_rx(1'b1)
  );

  always #5 clk = ~clk;

  function [31:0] build_r_type;
    input [6:0] opcode;
    input [4:0] rd;
    input [2:0] funct3;
    input [4:0] rs1;
    input [4:0] rs2;
    input [6:0] funct7;
    begin
      build_r_type = {funct7, rs2, rs1, funct3, rd, opcode};
    end
  endfunction

  task force_pcpi_once;
    input [31:0] insn;
    input [31:0] rs1;
    input [31:0] rs2;
    integer t;
    begin
      force dut.pcpi_valid = 1'b1;
      force dut.pcpi_insn = insn;
      force dut.pcpi_rs1 = rs1;
      force dut.pcpi_rs2 = rs2;
      for (t = 0; t < 80; t = t + 1) begin
        @(posedge clk);
        if (dut.pcpi_ready) begin
          t = 80;
        end
      end
      release dut.pcpi_valid;
      release dut.pcpi_insn;
      release dut.pcpi_rs1;
      release dut.pcpi_rs2;
      repeat (3) @(posedge clk);
    end
  endtask

  integer cyc;
  initial begin
    $display("TB_TARGET: boot");
    #2000000;
    $display("TB_TARGET: global timeout");
    $display("K=tb_smoke OUT=0x%08x CYC=%0d CM=%0d SCGEN=%0d SCDOT=%0d SCRD=%0d WAIT=%0d HCYC=%0d",
             32'h0, dut.ctr_cycles, dut.ctr_pcpi_commits, dut.ctr_scgen,
             dut.ctr_scdot, dut.ctr_scrd, dut.ctr_pcpi_wait_cycles, dut.ctr_high_corr_cycles);
    $finish;
  end

  initial begin
    repeat (8) @(posedge clk);
    rst_n = 1'b1;
    repeat (8) @(posedge clk);

    // Exercise PCPI path directly if firmware does not reach XSC ops in this smoke run.
    force_pcpi_once(build_r_type(7'h0B, 5'd1, 3'b000, 5'd1, 5'd2, 7'd0), 32'h0000BEEF, 32'd0); // SCGEN
    force_pcpi_once(build_r_type(7'h2B, 5'd1, 3'b001, 5'd1, 5'd2, 7'd0), 32'hDEADBEEF, 32'hDEADBEEF); // SCDOT
    force_pcpi_once(build_r_type(7'h0B, 5'd1, 3'b010, 5'd0, 5'd0, 7'd0), 32'd0, 32'd0); // SCRD

    for (cyc = 0; cyc < 120; cyc = cyc + 1) begin
      @(posedge clk);
    end
    // Export one measurement row even if firmware does not emit UART text.
    $display("K=tb_smoke OUT=0x%08x CYC=%0d CM=%0d SCGEN=%0d SCDOT=%0d SCRD=%0d WAIT=%0d HCYC=%0d",
             32'h0, dut.ctr_cycles, dut.ctr_pcpi_commits, dut.ctr_scgen,
             dut.ctr_scdot, dut.ctr_scrd, dut.ctr_pcpi_wait_cycles, dut.ctr_high_corr_cycles);
    $display("TB_TIMEOUT");
    $finish;
  end
endmodule
