.section .text.init, "ax", @progbits
.global _start

_start:
  la sp, __stack_top
  la t0, main
  jalr ra, t0
halt:
  j halt
