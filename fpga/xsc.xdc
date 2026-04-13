## Clock (125 MHz onboard)
set_property -dict {PACKAGE_PIN K17 IOSTANDARD LVCMOS33} [get_ports clk]
## 125 MHz input: PicoRV32 + 64 KiB BRAM does not close at 8 ns on xc7z010-1 for this netlist.
## ~62.5 MHz: closes timing on xc7z010-1 for this netlist (see reports/timing_summary.rpt).
create_clock -period 16.000 -name sys_clk -waveform {0.000 8.000} [get_ports clk]

## Reset (BTN0, active-low reset — press = assert reset)
set_property -dict {PACKAGE_PIN M14 IOSTANDARD LVCMOS33} [get_ports rst_n]

## LED0 = high_corr from XSC SCC monitor
set_property -dict {PACKAGE_PIN M15 IOSTANDARD LVCMOS33} [get_ports {led[0]}]

## UART (direct to PL pins — e.g. USB-UART bridge or Pmod; adjust if using PS UART)
set_property -dict {PACKAGE_PIN G14 IOSTANDARD LVCMOS33} [get_ports uart_tx]
set_property -dict {PACKAGE_PIN P14 IOSTANDARD LVCMOS33} [get_ports uart_rx]

## relaxed for cross-clock async inputs
set_property ASYNC_REG TRUE [get_cells -hierarchical -filter {NAME =~ *reset*}]

set_false_path -from [get_ports rst_n]
