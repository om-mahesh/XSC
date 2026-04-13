import math

def lfsr_galois(seed, length):
    state = seed & 0xFFFF
    bitstream = []
    # polynomial x^16 + x^14 + x^13 + x^11 + 1 => taps 16, 14, 13, 11
    # Galois mask for these taps (when shifting right):
    # bit 15, 13, 12, 10 -> 1011 0100 0000 0000 -> 0xB400
    for _ in range(length):
        bit = state & 1
        bitstream.append(bit)
        state >>= 1
        if bit:
            state ^= 0xB400
    return bitstream

s1 = lfsr_galois(0xDEAD, 256)
s2 = lfsr_galois(0xBEEF, 256)

p1 = sum(s1)/256
p2 = sum(s2)/256
sc = sum([a&b for a,b in zip(s1,s2)])/256
expected = p1 * p2
rmse = abs(sc - expected)
print(f"P1={p1:.4f}, P2={p2:.4f}, Exact={expected:.4f}, SC={sc:.4f}")
print(f"Absolute RMSE={rmse:.4f}")
