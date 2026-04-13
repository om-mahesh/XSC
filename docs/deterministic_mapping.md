# Deterministic Baseline Mapping Rules (A2)

This document defines fair mapping between stochastic and deterministic benchmark variants.

## Comparable workloads

- `dot_16`, `dot_64`, `dot_256`, `dot_1024`
- `fir_8`, `fir_16`, `fir_32`
- `matvec_16`
- `fc_64`, `fc_128`
- `conv_3x3_8`, `conv_3x3_16`
- `cnn_mac_chain`
- `tiny_mlp`, `tiny_cnn`

## Non-comparable workloads

- micro-instruction isolation workloads (`micro_*`) are ISA/microarchitecture probes and are excluded from deterministic algorithmic comparison.

## Fairness constraints

1. Preserve loop nests and trip counts between stochastic and deterministic variants.
2. Preserve input generation and workload shape.
3. Deterministic variant replaces stochastic bitstream-and-popcount inner operation with scalar `uint8 * uint8` MAC across matched lane count.
4. Report deterministic comparisons separately from SW-SC-vs-XSC results.
5. Do not claim deterministic parity for workloads listed as non-comparable.
