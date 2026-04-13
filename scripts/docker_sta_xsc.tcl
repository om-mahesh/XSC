read_liberty /work/openlane/runs/xsc_run/tmp/synthesis/trimmed.lib
read_verilog /work/synth_artifacts/xsc_mapped.v
link_design xsc_top
create_clock -period 10 [get_ports clk]
# Minimal constraints: ideal clock only (OpenSTA 2.5 collection helpers vary by build).
report_checks -path_delay max -digits 3
report_worst_slack -max
report_tns
