#!/bin/bash
set -e
cd /mnt/c/Users/omdag/OneDrive/Desktop/Xsc

echo "================================================"
echo "XSC v2 - Full Verification Run"
echo "================================================"

PASS=0
FAIL=0
ERRORS=""

run_test() {
    local name=$1
    local cmd=$2
    echo -n "[$name] Running... "
    if eval "$cmd" > /tmp/test_${name}.log 2>&1; then
        echo "PASS"
        PASS=$((PASS+1))
    else
        echo "FAIL"
        FAIL=$((FAIL+1))
        ERRORS="$ERRORS\n  FAILED: $name"
        tail -5 /tmp/test_${name}.log
    fi
}

# ── Test 1: SNG unit basic simulation ──────────────────────────────────────
cat > /tmp/tb_sng.v << 'EOF'
`timescale 1ns/1ps
module tb_sng;
  reg clk=0, rst_n=0, en=0;
  reg [15:0] seed;
  reg [2:0]  perm_sel;
  wire [31:0] bitstream;
  wire valid;

  sng_unit dut(.clk(clk),.rst_n(rst_n),.en(en),
               .seed(seed),.perm_sel(perm_sel),
               .bitstream(bitstream),.valid(valid));

  always #5 clk = ~clk;

  integer ones, i;
  reg [31:0] bs [0:7];

  initial begin
    $dumpfile("tb_sng.vcd"); $dumpvars(0,tb_sng);
    rst_n=0; en=0; seed=16'hDEAD; perm_sel=0;
    repeat(4) @(posedge clk);
    rst_n=1;

    // Test all 8 permutations
    for (i=0; i<8; i=i+1) begin
      perm_sel=i; en=1; seed=16'hDEAD;
      @(posedge clk); en=0;
      wait(valid);
      bs[i] = bitstream;
      ones = $countones(bitstream);
      if (ones < 11 || ones > 21)
        $display("FAIL perm %0d: P(1)=%0d/32 out of [11,21]", i, ones);
      else
        $display("PASS perm %0d: P(1)=%0d/32", i, ones);
    end

    // Test zero seed guard
    perm_sel=0; en=1; seed=16'h0000;
    @(posedge clk); en=0;
    wait(valid);
    if (bitstream === 32'h0)
      $display("FAIL zero-seed guard: output is all zero");
    else
      $display("PASS zero-seed guard: output non-zero = %h", bitstream);

    // Test permutations 0 and 1 differ
    if (bs[0] === bs[1])
      $display("FAIL perm 0 and 1 identical");
    else
      $display("PASS perm 0 != perm 1");

    $finish;
  end
endmodule
EOF

iverilog -g2012 -o /tmp/sim_sng \
  /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl/sng_unit.sv \
  /tmp/tb_sng.v 2>&1 && \
  vvp /tmp/sim_sng

# ── Test 2: SCC monitor warm-up suppression ────────────────────────────────
cat > /tmp/tb_scc.v << 'EOF'
`timescale 1ns/1ps
module tb_scc;
  reg clk=0, rst_n=0;
  reg sample_a=0, sample_b=0;
  reg load_en=0;
  reg [15:0] threshold = 16'd1638;
  wire [15:0] scc_reg;
  wire high_corr;

  scc_monitor dut(.clk(clk),.rst_n(rst_n),
                  .sample_a(sample_a),.sample_b(sample_b),
                  .load_en(load_en),.threshold(threshold),
                  .scc_reg(scc_reg),.high_corr(high_corr));

  always #5 clk = ~clk;

  integer i;
  integer early_assert = 0;

  initial begin
    $dumpfile("tb_scc.vcd"); $dumpvars(0,tb_scc);
    rst_n=0; repeat(4) @(posedge clk); rst_n=1;

    // Test D: warm-up suppression
    // Feed identical (maximally correlated) streams for 31 cycles
    // high_corr must stay 0 the whole time
    for (i=0; i<31; i=i+1) begin
      sample_a=1; sample_b=1;
      @(posedge clk);
      if (high_corr) begin
        $display("FAIL warm-up: high_corr asserted at cycle %0d (<32)", i);
        early_assert=1;
      end
    end
    if (!early_assert)
      $display("PASS warm-up: high_corr suppressed for first 31 cycles");

    // Continue to cycle 100 with identical streams - now high_corr should fire
    for (i=31; i<100; i=i+1) begin
      sample_a=1; sample_b=1;
      @(posedge clk);
    end
    if (high_corr)
      $display("PASS post-warmup: high_corr asserted at cycle 100 with identical streams");
    else
      $display("FAIL post-warmup: high_corr never asserted after warm-up with identical streams, scc_reg=%h", scc_reg);

    // Test A: independent streams - high_corr should stay low
    rst_n=0; @(posedge clk); rst_n=1;
    for (i=0; i<200; i=i+1) begin
      sample_a = i[0];
      sample_b = i[1];
      @(posedge clk);
    end
    if (!high_corr)
      $display("PASS independent: high_corr stays low for alternating streams");
    else
      $display("FAIL independent: high_corr fired on independent streams, scc_reg=%h", scc_reg);

    $finish;
  end
endmodule
EOF

iverilog -g2012 -o /tmp/sim_scc \
  /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl/scc_monitor.sv \
  /tmp/tb_scc.v 2>&1 && \
  vvp /tmp/sim_scc

# ── Test 3: SCDOT accumulator ──────────────────────────────────────────────
cat > /tmp/tb_scdot.v << 'EOF'
`timescale 1ns/1ps
module tb_scdot;
  reg clk=0, rst_n=0, en=0, is_acc=0, sync_clear=0;
  reg [31:0] rs1, rs2;
  reg high_corr=0;
  wire [31:0] result;
  wire done, stall;

  scdot_unit dut(.clk(clk),.rst_n(rst_n),.en(en),
                 .rs1(rs1),.rs2(rs2),.is_acc(is_acc),
                 .high_corr(high_corr),.sync_clear(sync_clear),
                 .result(result),.done(done),.stall(stall));

  always #5 clk = ~clk;

  task do_scdot(input [31:0] a, b);
    rs1=a; rs2=b; en=1;
    @(posedge clk); en=0;
    wait(done); @(posedge clk);
  endtask

  initial begin
    $dumpfile("tb_scdot.vcd"); $dumpvars(0,tb_scdot);
    rst_n=0; repeat(4) @(posedge clk); rst_n=1;

    // Test A: known result rs1=rs2=0xFFFFFFFF -> popcount=32
    sync_clear=1; @(posedge clk); sync_clear=0;
    do_scdot(32'hFFFFFFFF, 32'hFFFFFFFF);
    if (result===32'd32)
      $display("PASS Test A: popcount(all-ones AND all-ones)=32, got %0d", result);
    else
      $display("FAIL Test A: expected 32, got %0d", result);

    // Test B: zero result
    sync_clear=1; @(posedge clk); sync_clear=0;
    do_scdot(32'h00000000, 32'hFFFFFFFF);
    if (result===32'd0)
      $display("PASS Test B: popcount(zero AND ones)=0, got %0d", result);
    else
      $display("FAIL Test B: expected 0, got %0d", result);

    // Test C: 8 accumulations of 0xAAAAAAAA AND 0xAAAAAAAA = 16 per call = 128
    sync_clear=1; @(posedge clk); sync_clear=0;
    repeat(8) do_scdot(32'hAAAAAAAA, 32'hAAAAAAAA);
    if (result===32'd128)
      $display("PASS Test C: 8x SCDOT(0xAAAAAAAA,0xAAAAAAAA)=128, got %0d", result);
    else
      $display("FAIL Test C: expected 128, got %0d", result);

    // Test D: stall when high_corr
    sync_clear=1; @(posedge clk); sync_clear=0;
    rs1=32'hFFFFFFFF; rs2=32'hFFFFFFFF; en=1; high_corr=1;
    @(posedge clk); en=0;
    if (stall)
      $display("PASS Test D: stall asserted when high_corr=1");
    else
      $display("FAIL Test D: stall not asserted when high_corr=1");
    high_corr=0;
    wait(done); @(posedge clk);

    // Test E: SCACC mode
    sync_clear=1; @(posedge clk); sync_clear=0;
    is_acc=1; rs1=32'hF0F0F0F0; en=1;
    @(posedge clk); en=0;
    wait(done); @(posedge clk); is_acc=0;
    if (result===32'd16)
      $display("PASS Test E: SCACC popcount(0xF0F0F0F0)=16, got %0d", result);
    else
      $display("FAIL Test E: expected 16, got %0d", result);

    $finish;
  end
endmodule
EOF

iverilog -g2012 -o /tmp/sim_scdot \
  /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl/scdot_unit.sv \
  /tmp/tb_scdot.v 2>&1 && \
  vvp /tmp/sim_scdot

echo ""
echo "================================================"
echo "All simulations complete."
echo "VCD wavefiles: /tmp/tb_sng.vcd  /tmp/tb_scc.vcd  /tmp/tb_scdot.vcd"
echo "To view: gtkwave /tmp/tb_scc.vcd &"
echo "================================================"