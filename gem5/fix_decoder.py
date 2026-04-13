#!/usr/bin/env python3
"""Fix the XSC decoder injection to use ROp format."""
import sys

DECODER = '/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v/src/arch/riscv/isa/decoder.isa'

NEW_XSC_BLOCK = '''        // ---- XSC Stochastic Computing Extension ----
        // custom-0 (0x0B): SCGEN funct3=0, SCACC funct3=1, SCRD funct3=2
        0x0b: decode FUNCT3 {
            0x0: ROp::scgen({{
                uint16_t seed = (uint16_t)(Rs1 & 0xFFFF);
                uint8_t  perm = (uint8_t)(Rs2 & 0x7);
                if (!seed) seed = 1;
                uint16_t lfsr = seed;
                uint32_t xbstream = 0;
                for (uint32_t xk = 0; xk < 32; xk++) {
                    uint32_t xb = 0;
                    switch (perm & 7) {
                        case 0: xb=(lfsr>>0)&1; break;
                        case 1: xb=(lfsr>>3)&1; break;
                        case 2: xb=(lfsr>>7)&1; break;
                        case 3: xb=(lfsr>>11)&1; break;
                        case 4: xb=((lfsr>>0)^(lfsr>>5))&1; break;
                        case 5: xb=((lfsr>>2)^(lfsr>>9))&1; break;
                        case 6: xb=((lfsr>>4)^(lfsr>>13))&1; break;
                        case 7: xb=((lfsr>>6)^(lfsr>>15))&1; break;
                    }
                    xbstream |= (xb << xk);
                    uint16_t fb = lfsr & 1; lfsr >>= 1; if (fb) lfsr ^= 0xB400;
                }
                Rd = xbstream;
            }}, IsInteger);
            0x1: ROp::scacc({{
                Rd = Rd + (uint32_t)__builtin_popcount((uint32_t)Rs1);
            }}, IsInteger);
            0x2: ROp::scrd({{
                Rd = 0;
            }}, IsInteger);
        }
        // custom-1 (0x2B): SCDOT funct3=1
        0x2b: decode FUNCT3 {
            0x1: ROp::scdot({{
                uint32_t xand = (uint32_t)Rs1 & (uint32_t)Rs2;
                Rd = Rd + (uint32_t)__builtin_popcount(xand);
            }}, IsInteger);
        }
'''

with open(DECODER) as f:
    content = f.read()

if 'XSC Stochastic' not in content:
    print('ERROR: XSC block not found in decoder.isa')
    sys.exit(1)

# Find start/end of the XSC block and replace it entirely
import re
# Match everything from the comment to the closing '}'  of the 0x2b block
pattern = r'        // ---- XSC Stochastic.*?        }\s*\n'
m = re.search(pattern, content, re.DOTALL)
if m:
    content = content[:m.start()] + NEW_XSC_BLOCK + content[m.end():]
    with open(DECODER, 'w') as f:
        f.write(content)
    print(f'Updated XSC block at char {m.start()}-{m.end()}')
    print('Done.')
else:
    print('Regex did not match. Showing XSC context:')
    idx = content.index('XSC Stochastic')
    print(repr(content[idx:idx+500]))
