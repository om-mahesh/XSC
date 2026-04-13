# Zybo Z7010 Constraints (USB-UART via Zynq Bridge)

# 125 MHz Clock from Zybo PL Oscillator (connected to K17)
set_property -dict { PACKAGE_PIN K17   IOSTANDARD LVCMOS33 } [get_ports { clk }]; 
create_clock -add -name sys_clk_pin -period 8.000 -waveform {0 4.000} [get_ports { clk }];

# Reset Button (User Button 0 on Zybo Z7) - Active High
set_property -dict { PACKAGE_PIN K18   IOSTANDARD LVCMOS33 } [get_ports { reset_btn }]; 

# Status LED (LD4 on Zybo Z7)
set_property -dict { PACKAGE_PIN M14   IOSTANDARD LVCMOS33 } [get_ports { led_heartbeat }];
