#!/usr/bin/env python3
import sys

# Converts a binary file to a 32-bit hex file (one 32-bit word per line)
# Suitable for Verilog $readmemh

def bin_to_hex(bin_filename, hex_filename, size_bytes=8192):
    with open(bin_filename, "rb") as f:
        bin_data = f.read()

    # Pad with zeros to 8KB
    if len(bin_data) < size_bytes:
        bin_data += b"\x00" * (size_bytes - len(bin_data))
    
    with open(hex_filename, "w") as f:
        # PicoRV32/Vivado hex is often read as big-endian per-word or depends on core endianness.
        # But riscv32 is little-endian. $readmemh reads bytes in order?
        # Vivado $readmemh on 32-bit memory expects the full 32-bit word per line.
        # So we read 4 bytes and print as hex.
        for i in range(0, size_bytes, 4):
            word = bin_data[i:i+4]
            # Since PicoRV32 is LE, but $readmemh expects the most significant byte first in the hex string?
            # Actually, Vivado's $readmemh(hex_string) treats "ABCDEF01" as 0xABCDEF01.
            # Our binary is [0x01, 0xEF, 0xCD, 0xAB] for 0xABCDEF01?
            # No, binary [0x01, 0xEF, 0xCD, 0xAB] means word = 0xABCDEF01 in LE.
            # So we pack them into an integer.
            val = word[0] | (word[1] << 8) | (word[2] << 16) | (word[3] << 24)
            f.write(f"{val:08x}\n")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: makehex.py input.bin output.hex")
        sys.exit(1)
    bin_to_hex(sys.argv[1], sys.argv[2])
