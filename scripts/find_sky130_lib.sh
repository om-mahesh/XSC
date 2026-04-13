#!/usr/bin/env bash
set -e
for p in \
  /tmp/sky130/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib \
  /usr/share/pdk/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib \
  /opt/pdk/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
do
  if test -f "$p"; then echo "$p"; exit 0; fi
done
find /tmp/sky130 -name 'sky130_fd_sc_hd__tt_025C_1v80.lib' 2>/dev/null | head -1 || true
