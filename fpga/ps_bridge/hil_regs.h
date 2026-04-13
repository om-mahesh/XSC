#ifndef PS_BRIDGE_HIL_REGS_H
#define PS_BRIDGE_HIL_REGS_H

// Offsets from HIL_BASE (grep XPAR_*_S_AXI_HIL_*BASEADDR in xparameters.h after export)
#define HIL_OFF_CTRL 0x00u
#define HIL_OFF_TEST_SEL 0x04u
#define HIL_OFF_ARG0 0x08u
#define HIL_OFF_ARG1 0x0Cu
#define HIL_OFF_ARG2 0x10u
#define HIL_OFF_STATUS 0x14u
#define HIL_OFF_TEST_ID 0x18u
#define HIL_OFF_RESULT0 0x1Cu
#define HIL_OFF_RESULT1 0x20u
#define HIL_OFF_RESULT2 0x24u

#define STAT_BUSY 0x01u
#define STAT_DONE 0x02u
#define STAT_PASS 0x04u
#define STAT_FAIL 0x08u
#define STAT_HC 0x10u

#define CTRL_RESET 0x01u
#define CTRL_START 0x02u
#define CTRL_CLR_DONE 0x04u

#endif
