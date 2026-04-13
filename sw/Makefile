# Makefile for XSC Firmware on PicoRV32
CROSS_COMPILE ?= riscv64-linux-gnu-
CC = $(CROSS_COMPILE)gcc
OBJCOPY = $(CROSS_COMPILE)objcopy
OBJDUMP = $(CROSS_COMPILE)objdump

# RV32IMC support (PicoRV32 configured for RV32IMC in my top-level wrapper)
CFLAGS = -march=rv32imc -mabi=ilp32 -Os -ffreestanding -nostdlib -I.
LDFLAGS = -T sections.lds -nostdlib -Wl,--no-warn-rwx-segments

TARGET = test_xsc
BIN = $(TARGET).bin
HEX = firmware.hex

all: $(HEX)

$(TARGET).elf: $(TARGET).c
	$(CC) $(CFLAGS) $(LDFLAGS) $< -o $@

$(BIN): $(TARGET).elf
	$(OBJCOPY) -O binary $< $@

$(HEX): $(BIN)
	python3 makehex.py $< $@

clean:
	rm -f $(TARGET).elf $(BIN) $(HEX)

disasm: $(TARGET).elf
	$(OBJDUMP) -D $<

.PHONY: all clean disasm
