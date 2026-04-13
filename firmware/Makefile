# Run from this directory: make
PREFIX ?= riscv32-unknown-elf-
CC = $(PREFIX)gcc
OBJCOPY = $(PREFIX)objcopy

CFLAGS = -march=rv32im -mabi=ilp32 -O2 -ffreestanding -nostdlib -Wall \
         -ffunction-sections -fdata-sections
LDFLAGS = -Tlink.ld -nostdlib -static -Wl,--gc-sections

ELF = firmware.elf
MEM = firmware.mem
SRC ?= xsc_test.c

all: $(MEM)
	cp $(MEM) ../fpga/firmware.mem

$(ELF): crt0.S $(SRC) hil_reg_map.h link.ld
	$(CC) $(CFLAGS) $(LDFLAGS) crt0.S $(SRC) -o $@

$(MEM): $(ELF)
	$(OBJCOPY) -O verilog $< $@

clean:
	rm -f $(ELF) $(MEM) ../fpga/firmware.mem

.PHONY: all clean
