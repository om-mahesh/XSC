"""
RTL-accurate reference models for XSC v2 (L/SCC parity with rtl/scc_monitor.sv,
sng permutations from verification/xsc_verify.py).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


MASK64 = (1 << 64) - 1

# |SCC| > 0.1 in Q1.14 (rtl/include/xsc_pkg.sv THRESHOLD_DEFAULT)
THRESHOLD_Q1_14_DEFAULT = 1638


def isqrt_floor_sv26(x: int) -> int:
    """13-bit isqrt matching rtl/scc_monitor.sv isqrt #(.BIT_WIDTH(26))."""
    x &= (1 << 26) - 1
    ys = 0
    bm = 0x1000
    while bm:
        if (ys | bm) * (ys | bm) <= x:
            ys |= bm
        bm >>= 1
    return ys & ((1 << 13) - 1)


class LFSR16:
    POLY = 0xB400

    def __init__(self, seed: int) -> None:
        if seed == 0:
            seed = 1
        self.state = seed & 0xFFFF

    def step(self) -> None:
        fb = self.state & 1
        self.state = (self.state >> 1) & 0xFFFF
        if fb:
            self.state ^= self.POLY

    def permuted_bit(self, perm_sel: int) -> int:
        s = self.state
        p = perm_sel & 7
        if p == 0:
            return s & 1
        if p == 1:
            return (s >> 3) & 1
        if p == 2:
            return (s >> 7) & 1
        if p == 3:
            return (s >> 11) & 1
        if p == 4:
            return ((s & 1) ^ ((s >> 5) & 1)) & 1
        if p == 5:
            return (((s >> 2) & 1) ^ ((s >> 9) & 1)) & 1
        if p == 6:
            return (((s >> 4) & 1) ^ ((s >> 13) & 1)) & 1
        return (((s >> 6) & 1) ^ ((s >> 15) & 1)) & 1


def scgen_word_from_seed(seed: int, perm: int) -> int:
    lfsr = LFSR16(seed)
    return scgen_word(lfsr, perm)


def scgen_word(lfsr: LFSR16, perm: int) -> int:
    out = 0
    for k in range(32):
        b = lfsr.permuted_bit(perm)
        out |= b << k
        lfsr.step()
    return out


def scgen_bits_n(lfsr: LFSR16, perm: int, n: int) -> int:
    """Low n bits of a conceptual stream (LSB = first bit in time)."""
    v = 0
    for k in range(n):
        v |= lfsr.permuted_bit(perm) << k
        lfsr.step()
    return v


@dataclass
class SCCMonitorFullRange:
    """
    64-bit sliding window + full Pearson in Q1.14, matching scc_monitor.sv.
    """

    threshold: int = THRESHOLD_Q1_14_DEFAULT
    window_a: int = 0
    window_b: int = 0
    sample_count: int = 0
    scc_reg: int = 0  # signed 16 stored in NBA semantics for compare

    def reset(self) -> None:
        self.window_a = 0
        self.window_b = 0
        self.sample_count = 0
        self.scc_reg = 0

    def _signed16(self, x: int) -> int:
        x &= 0xFFFF
        if x >= 0x8000:
            return x - 0x10000
        return x

    def step(self, bit_a: int, bit_b: int, valid: bool = True) -> Tuple[int, int]:
        """Returns (scc_reg_after_ff, high_corr) aligned to sampled scc_reg like SV."""
        if not valid:
            return self.scc_reg, 0
        self.window_a = ((self.window_a << 1) | (bit_a & 1)) & MASK64
        self.window_b = ((self.window_b << 1) | (bit_b & 1)) & MASK64
        if self.sample_count < 64:
            self.sample_count += 1

        cnt_a = bin(self.window_a).count("1")
        cnt_b = bin(self.window_b).count("1")
        cnt_ab = bin(self.window_a & self.window_b).count("1")
        n_times_ab = cnt_ab << 6
        pa_times_pb = cnt_a * cnt_b
        numerator = int(n_times_ab - pa_times_pb)

        n_minus_a = 64 - cnt_a
        n_minus_b = 64 - cnt_b
        var_a_12 = cnt_a * n_minus_a
        var_b_12 = cnt_b * n_minus_b
        var_product = var_a_12 * var_b_12
        sqrt_vp = isqrt_floor_sv26(var_product)

        if sqrt_vp == 0:
            scc_scaled = 0
        else:
            num_scaled = numerator * 16384
            # SV: signed divide by positive sqrt
            scc_scaled = int(num_scaled // sqrt_vp)
            if scc_scaled > 0x7FFFFFFF:
                scc_scaled = 0x7FFFFFFF
            if scc_scaled < -0x80000000:
                scc_scaled = -0x80000000

        if scc_scaled > 32767:
            scc_clamped = 32767
        elif scc_scaled < -32768:
            scc_clamped = -32768
        else:
            scc_clamped = scc_scaled & 0xFFFF
            if scc_clamped >= 0x8000:
                scc_clamped -= 0x10000

        if self.sample_count >= 32:
            self.scc_reg = scc_clamped
        else:
            self.scc_reg = 0

        thr = self.threshold
        if thr < 0:
            thr_abs = -thr
        else:
            thr_abs = thr
        sr = self._signed16(self.scc_reg)
        hc = int(
            self.sample_count >= 32
            and (sr > thr_abs or sr < -thr_abs)
        )
        return self.scc_reg, hc


def scc_estimate_combinational(window_a: int, window_b: int) -> int:
    """Pure combinational Q1.14 estimate (same math as SV, no pipeline)."""
    window_a &= MASK64
    window_b &= MASK64
    cnt_a = bin(window_a).count("1")
    cnt_b = bin(window_b).count("1")
    cnt_ab = bin(window_a & window_b).count("1")
    numerator = int((cnt_ab << 6) - cnt_a * cnt_b)
    var_a_12 = cnt_a * (64 - cnt_a)
    var_b_12 = cnt_b * (64 - cnt_b)
    var_product = var_a_12 * var_b_12
    sqrt_vp = isqrt_floor_sv26(var_product)
    if sqrt_vp == 0:
        return 0
    scc_scaled = int((numerator * 16384) // sqrt_vp)
    if scc_scaled > 32767:
        return 32767
    if scc_scaled < -32768:
        return -32768
    return scc_scaled if scc_scaled < 32768 else scc_scaled - 0x10000


def pearson_binary_population(p_a: float, p_b: float, rho: float) -> float:
    """Population Pearson for Bernoulli marginals p_a, p_b with target correlation rho (feasibility-clamped)."""
    import math

    va = p_a * (1.0 - p_a)
    vb = p_b * (1.0 - p_b)
    if va <= 0.0 or vb <= 0.0:
        return 0.0
    cov = float(rho) * math.sqrt(va * vb)
    p11 = p_a * p_b + cov
    lo = max(0.0, p_a + p_b - 1.0)
    hi = min(p_a, p_b)
    p11 = min(hi, max(lo, p11))
    return float((p11 - p_a * p_b) / math.sqrt(va * vb))


def approximate_scc_p_half_q14(cnt_ab: int, cnt_a: int, cnt_b: int) -> int:
    """8-ish-bit style legacy: scc_raw = numerator >>> 3, returned as integer (not Q1.14)."""
    n = 64
    num = n * cnt_ab - cnt_a * cnt_b
    s = num >> 3
    if s > 127:
        return 127
    if s < -128:
        return -128
    return int(s)


def popcount_u32(x: int) -> int:
    x &= 0xFFFFFFFF
    return bin(x).count("1")

