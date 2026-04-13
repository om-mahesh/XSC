## Zybo Z7-10 — Zynq wrapper (fabric clock comes from PS FCLK_CLK0, not K17)
## Reset + status LED only on PL

set_property -dict {PACKAGE_PIN M14 IOSTANDARD LVCMOS33} [get_ports rst_n]
set_property -dict {PACKAGE_PIN M15 IOSTANDARD LVCMOS33} [get_ports {led[0]}]

set_property ASYNC_REG TRUE [get_cells -hierarchical -filter {NAME =~ *reset*}]
set_false_path -from [get_ports rst_n]

