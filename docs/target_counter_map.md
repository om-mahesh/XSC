# Target Counter Map (`picorv32_xsc_top`)

Memory-mapped counters for target-aligned cycle studies:

- `0x2000_0000` : total cycles
- `0x2000_0004` : committed PCPI instructions
- `0x2000_0008` : committed `SCGEN`
- `0x2000_000C` : committed `SCDOT`
- `0x2000_0010` : committed `SCRD`
- `0x2000_0014` : committed `SCWT`
- `0x2000_0018` : cycles with `pcpi_wait=1`
- `0x2000_001C` : cycles with `high_corr=1`
- `0x2000_0020` : write any value to clear all counters

These counters are intended for firmware-driven measurement and Verilator/FPGA logging.
