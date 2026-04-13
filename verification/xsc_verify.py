#!/usr/bin/env python3
"""
XSC v2 Standalone Verification Framework
Simulates key RTL components in Python for verification
Does not require iverilog/cocotb for basic functional testing
"""

import sys
import struct

class LFSRSimulator:
    """16-bit Galois LFSR for SNG unit simulation"""

    def __init__(self, seed):
        if seed == 0:
            seed = 0x0001
        self.state = seed & 0xFFFF

    def step(self):
        """Execute one LFSR cycle"""
        feedback = self.state & 1
        self.state >>= 1
        if feedback:
            self.state ^= 0xB400
        self.state &= 0xFFFF

    def get_bit(self):
        """Get current output bit"""
        return self.state & 1

    def permute_output(self, perm_sel):
        """Get permuted output based on perm_sel (0..7)"""
        perm_sel = perm_sel & 0x7
        if perm_sel == 0:
            return self.state & 1
        elif perm_sel == 1:
            return (self.state >> 3) & 1
        elif perm_sel == 2:
            return (self.state >> 7) & 1
        elif perm_sel == 3:
            return (self.state >> 11) & 1
        elif perm_sel == 4:
            return ((self.state & 1) ^ ((self.state >> 8) & 1))
        elif perm_sel == 5:
            return (((self.state >> 2) & 1) ^ ((self.state >> 10) & 1))
        elif perm_sel == 6:
            return (((self.state >> 4) & 1) ^ ((self.state >> 12) & 1))
        elif perm_sel == 7:
            return (((self.state >> 6) & 1) ^ ((self.state >> 14) & 1))
        return 0


class SNGUnitSimulator:
    """Simulate SNG unit behavior"""

    def __init__(self, seed, perm_sel):
        self.lfsr = LFSRSimulator(seed)
        self.perm_sel = perm_sel
        self.bitstream = 0

    def generate(self):
        """Generate 32-bit bitstream"""
        self.bitstream = 0
        for bit_pos in range(32):
            bit = self.lfsr.permute_output(self.perm_sel)
            self.bitstream |= (bit << bit_pos)
            self.lfsr.step()
        return self.bitstream


class SCCMonitorSimulator:
    """Simulate SCC monitor with 64-sample window"""

    def __init__(self, threshold=1638):
        self.window_a = 0
        self.window_b = 0
        self.threshold = threshold
        self.sample_count = 0
        self.sample_count_delayed = 0  # Delayed version for pipeline
        self.scc_reg = 0
        self.high_corr = 0

    def feed_samples(self, bit_a, bit_b):
        """Feed one sample bit to each stream"""
        self.window_a = ((self.window_a >> 1) | ((bit_a & 1) << 63))
        self.window_b = ((self.window_b >> 1) | ((bit_b & 1) << 63))

        # Update sample count (happens first in RTL)
        if self.sample_count < 64:
            self.sample_count += 1

        # Use DELAYED sample_count for high_corr gate (RTL separate always_ff blocks)
        if self.sample_count_delayed >= 32:
            self._compute_scc()

        # Update delayed counter for NEXT cycle
        self.sample_count_delayed = self.sample_count

    def _compute_scc(self):
        """Compute SCC using corrected formula"""
        # Count bits
        cnt_a = bin(self.window_a).count('1')
        cnt_b = bin(self.window_b).count('1')
        cnt_ab = bin(self.window_a & self.window_b).count('1')

        N = 64

        # Numerator
        numerator = int(N * cnt_ab - cnt_a * cnt_b)

        # Variance terms
        var_a = cnt_a * (N - cnt_a)
        var_b = cnt_b * (N - cnt_b)

        # Try to compute denominator
        if var_a == 0 or var_b == 0:
            self.scc_reg = 0
            self.high_corr = 0
            return

        try:
            import math
            denom = math.sqrt(var_a * var_b)
            scc_float = numerator / denom

            # Convert to Q1.14
            scc_q1_14 = int(scc_float * 16384)

            # Clamp to [-32768, 32767]
            if scc_q1_14 > 32767:
                scc_q1_14 = 32767
            elif scc_q1_14 < -32768:
                scc_q1_14 = -32768

            self.scc_reg = scc_q1_14 & 0xFFFF

            # Compute absolute value for threshold
            if scc_q1_14 < 0:
                abs_scc = (-scc_q1_14) & 0xFFFF
            else:
                abs_scc = scc_q1_14 & 0xFFFF

            # FIXED: Gate high_corr with delayed warm-up counter (RTL pipeline delay)
            # The gate check uses sample_count from PREVIOUS cycle due to separate always_ff blocks
            if self.sample_count_delayed >= 32:
                self.high_corr = 1 if abs_scc > self.threshold else 0
            else:
                self.high_corr = 0
        except:
            self.scc_reg = 0
            self.high_corr = 0


class SCDOTUnitSimulator:
    """Simulate SCDOT unit behavior"""

    def __init__(self):
        self.accumulator = 0
        self.high_corr_stall_cycles = 0

    def popcount(self, x):
        """Count set bits"""
        return bin(x & 0xFFFFFFFF).count('1')

    def execute_scdot(self, rs1, rs2, high_corr_flag):
        """Execute SCDOT operation"""
        and_product = rs1 & rs2
        popcount_val = self.popcount(and_product)

        if high_corr_flag:
            self.high_corr_stall_cycles = 1
            return None  # Stalled
        else:
            self.accumulator = (self.accumulator + popcount_val) & 0xFFFFFFFF
            return self.accumulator

    def execute_scacc(self, rs1, high_corr_flag):
        """Execute SCACC operation"""
        popcount_val = self.popcount(rs1)

        if high_corr_flag:
            self.high_corr_stall_cycles = 1
            return None
        else:
            self.accumulator = (self.accumulator + popcount_val) & 0xFFFFFFFF
            return self.accumulator


def test_sng_unit():
    """Test 1: SNG Unit - All permutations"""
    print("\n" + "="*60)
    print("TEST 1: SNG Unit - Permutation Testing")
    print("="*60)

    results = {}
    seed_val = 0xDEAD

    for perm in range(8):
        bitcount = 0
        total_bits = 0

        # Generate 256 bits over 8 calls
        for call in range(8):
            gen = SNGUnitSimulator(seed_val, perm)
            bitstream = gen.generate()

            for bit_pos in range(32):
                if (bitstream >> bit_pos) & 1:
                    bitcount += 1
                total_bits += 1

        p_one = bitcount / total_bits if total_bits > 0 else 0
        pass_test = 0.35 <= p_one <= 0.65

        results[perm] = {
            'bitcount': bitcount,
            'total': total_bits,
            'p_one': p_one,
            'pass': pass_test
        }

        status = "PASS" if pass_test else "FAIL"
        print(f"  Perm {perm}: {bitcount}/{total_bits} bits, P(1)={p_one:.3f} ... {status}")

    # Zero-seed guard test
    print("\nZero-seed guard test:")
    gen = SNGUnitSimulator(0x0000, 0)
    bitstream = gen.generate()
    is_zero = (bitstream == 0)
    print(f"  Seed 0x0000 -> 0x{bitstream:08X}, all_zero={is_zero} ... {'FAIL' if is_zero else 'PASS'}")

    # Permutation independence test
    print("\nPermutation independence test:")
    gen0 = SNGUnitSimulator(0xABCD, 0)
    bs0 = gen0.generate()
    gen1 = SNGUnitSimulator(0xABCD, 1)
    bs1 = gen1.generate()
    different = (bs0 != bs1)
    print(f"  Perm0: 0x{bs0:08X}")
    print(f"  Perm1: 0x{bs1:08X}")
    print(f"  Different: {different} ... {'PASS' if different else 'FAIL'}")

    return results


def test_scc_monitor():
    """Test 2: SCC Monitor"""
    print("\n" + "="*60)
    print("TEST 2: SCC Monitor - Correlation Detection")
    print("="*60)

    # Test A: Zero correlation (independent streams)
    print("\nTest A: Independent streams (zero correlation)")
    scc_mon = SCCMonitorSimulator(threshold=1638)
    lfsr_a = LFSRSimulator(0x1234)
    lfsr_b = LFSRSimulator(0x5678)

    for cycle in range(128):
        bit_a = lfsr_a.get_bit()
        bit_b = lfsr_b.get_bit()
        scc_mon.feed_samples(bit_a, bit_b)
        lfsr_a.step()
        lfsr_b.step()

    scc_float_a = (scc_mon.scc_reg / 16384.0) if not (scc_mon.scc_reg & 0x8000) else -(((~scc_mon.scc_reg & 0xFFFF) + 1) / 16384.0)
    print(f"  SCC value: 0x{scc_mon.scc_reg:04X} ({scc_float_a:.4f})")
    print(f"  High_corr: {scc_mon.high_corr}")
    test_a_pass = (abs(scc_float_a) < 0.1) and (scc_mon.high_corr == 0)
    print(f"  Result: {'PASS' if test_a_pass else 'FAIL'}")

    # Test B: Maximum positive correlation (identical streams)
    print("\nTest B: Identical streams (max positive correlation)")
    scc_mon = SCCMonitorSimulator(threshold=1638)
    lfsr = LFSRSimulator(0xDEAD)

    for cycle in range(96):
        bit = lfsr.get_bit()
        scc_mon.feed_samples(bit, bit)
        lfsr.step()

    scc_float_b = (scc_mon.scc_reg / 16384.0) if not (scc_mon.scc_reg & 0x8000) else -(((~scc_mon.scc_reg & 0xFFFF) + 1) / 16384.0)
    print(f"  SCC value: 0x{scc_mon.scc_reg:04X} ({scc_float_b:.4f})")
    print(f"  High_corr: {scc_mon.high_corr}")
    test_b_pass = (scc_float_b > 0.95) and (scc_mon.high_corr == 1)
    print(f"  Result: {'PASS' if test_b_pass else 'FAIL'}")

    # Test C: Maximum negative correlation (inverted streams)
    print("\nTest C: Inverted streams (max negative correlation)")
    scc_mon = SCCMonitorSimulator(threshold=1638)
    lfsr = LFSRSimulator(0xBEEF)

    for cycle in range(96):
        bit = lfsr.get_bit()
        scc_mon.feed_samples(bit, 1 - bit)
        lfsr.step()

    scc_float_c = (scc_mon.scc_reg / 16384.0) if not (scc_mon.scc_reg & 0x8000) else -(((~scc_mon.scc_reg & 0xFFFF) + 1) / 16384.0)
    print(f"  SCC value: 0x{scc_mon.scc_reg:04X} ({scc_float_c:.4f})")
    print(f"  High_corr: {scc_mon.high_corr}")
    test_c_pass = (scc_float_c < -0.95) and (scc_mon.high_corr == 1)
    print(f"  Result: {'PASS' if test_c_pass else 'FAIL'}")

    # Test D: Warm-up suppression
    print("\nTest D: Warm-up suppression (first 32 cycles)")
    scc_mon = SCCMonitorSimulator(threshold=1638)
    lfsr = LFSRSimulator(0xCAFE)
    high_corr_warmup = 0

    for cycle in range(40):
        bit = lfsr.get_bit()
        scc_mon.feed_samples(bit, bit)
        lfsr.step()
        if cycle < 32 and scc_mon.high_corr == 1:
            high_corr_warmup = 1

    high_corr_after = scc_mon.high_corr
    test_d_pass = (high_corr_warmup == 0) and (high_corr_after == 1)
    print(f"  High_corr during warmup [0..32): {high_corr_warmup}")
    print(f"  High_corr after warmup: {high_corr_after}")
    print(f"  Result: {'PASS' if test_d_pass else 'FAIL'}")

    return {
        'test_a': test_a_pass,
        'test_b': test_b_pass,
        'test_c': test_c_pass,
        'test_d': test_d_pass
    }


def test_scdot_unit():
    """Test 3: SCDOT Unit"""
    print("\n" + "="*60)
    print("TEST 3: SCDOT Unit - Popcount and Accumulation")
    print("="*60)

    # Test A: Known dot product
    print("\nTest A: 0xFFFFFFFF & 0xFFFFFFFF -> popcount=32")
    dot_unit = SCDOTUnitSimulator()
    dot_unit.accumulator = 0
    result_a = dot_unit.execute_scdot(0xFFFFFFFF, 0xFFFFFFFF, False)
    test_a_pass = (result_a == 32)
    print(f"  Result: {result_a} (expected 32) ... {'PASS' if test_a_pass else 'FAIL'}")

    # Test B: Zero input
    print("\nTest B: 0x00000000 & 0xFFFFFFFF -> no accumulation")
    dot_unit.accumulator = 32
    result_b = dot_unit.execute_scdot(0x00000000, 0xFFFFFFFF, False)
    test_b_pass = (result_b == 32)
    print(f"  Result: {result_b} (expected 32, unchanged) ... {'PASS' if test_b_pass else 'FAIL'}")

    # Test C: Accumulation over 8 calls
    print("\nTest C: Accumulation (0xAAAAAAAA x 8 calls)")
    dot_unit = SCDOTUnitSimulator()
    dot_unit.accumulator = 0
    pattern = 0xAAAAAAAA
    per_call = dot_unit.popcount(pattern)
    print(f"  Popcount(0x{pattern:08X}) = {per_call}")

    for call in range(8):
        dot_unit.execute_scdot(pattern, pattern, False)

    expected_total = per_call * 8
    test_c_pass = (dot_unit.accumulator == expected_total)
    print(f"  After 8 calls: accumulator = {dot_unit.accumulator} (expected {expected_total}) ... {'PASS' if test_c_pass else 'FAIL'}")

    # Test D: SCACC mode
    print("\nTest D: SCACC mode (popcount rs1 only)")
    dot_unit = SCDOTUnitSimulator()
    dot_unit.accumulator = 0
    result_d = dot_unit.execute_scacc(0xF0F0F0F0, False)
    expected_d = 16
    test_d_pass = (result_d == expected_d)
    print(f"  Popcount(0xF0F0F0F0) = {result_d} (expected {expected_d}) ... {'PASS' if test_d_pass else 'FAIL'}")

    return {
        'test_a': test_a_pass,
        'test_b': test_b_pass,
        'test_c': test_c_pass,
        'test_d': test_d_pass
    }


def test_instruction_encoding():
    """Test instruction encoding correctness"""
    print("\n" + "="*60)
    print("TEST 4: Instruction Encoding Verification")
    print("="*60)

    def encode_r_type(opcode, rd, funct3, rs1, rs2, funct7):
        insn = 0
        insn |= (opcode & 0x7F)
        insn |= ((rd & 0x1F) << 7)
        insn |= ((funct3 & 0x7) << 12)
        insn |= ((rs1 & 0x1F) << 15)
        insn |= ((rs2 & 0x1F) << 20)
        insn |= ((funct7 & 0x7F) << 25)
        return insn

    # SCGEN: opcode=0x0B, funct3=0b000
    scgen = encode_r_type(0x0B, 1, 0b000, 2, 3, 0x00)
    print(f"SCGEN (rd=1, rs1=2, rs2=3): 0x{scgen:08X}")
    print(f"  opcode={scgen & 0x7F:02X} (expect 0x0B)")
    print(f"  funct3={(scgen >> 12) & 0x7:03b} (expect 000)")

    # SCDOT: opcode=0x2B, funct3=0b001
    scdot = encode_r_type(0x2B, 4, 0b001, 5, 6, 0x00)
    print(f"SCDOT (rd=4, rs1=5, rs2=6): 0x{scdot:08X}")
    print(f"  opcode={scdot & 0x7F:02X} (expect 0x2B)")
    print(f"  funct3={(scdot >> 12) & 0x7:03b} (expect 001)")

    # SCRD: opcode=0x0B, funct3=0b010
    scrd = encode_r_type(0x0B, 7, 0b010, 0, 0, 0x00)
    print(f"SCRD (rd=7): 0x{scrd:08X}")
    print(f"  opcode={scrd & 0x7F:02X} (expect 0x0B)")
    print(f"  funct3={(scrd >> 12) & 0x7:03b} (expect 010)")

    # SCWT: opcode=0x0B, funct3=0b011
    scwt = encode_r_type(0x0B, 8, 0b011, 9, 0, 0x00)
    print(f"SCWT (rd=8, rs1=9): 0x{scwt:08X}")
    print(f"  opcode={scwt & 0x7F:02X} (expect 0x0B)")
    print(f"  funct3={(scwt >> 12) & 0x7:03b} (expect 011)")

    return True


if __name__ == '__main__':
    print("\n" + "="*60)
    print("XSC v2 STANDALONE VERIFICATION FRAMEWORK")
    print("Python-based simulation (no iverilog required)")
    print("="*60)

    test_sng_unit()
    test_scc_monitor()
    test_scdot_unit()
    test_instruction_encoding()

    print("\n" + "="*60)
    print("Verification suite execution complete")
    print("="*60)
