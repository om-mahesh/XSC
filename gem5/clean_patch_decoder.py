#!/usr/bin/env python3
"""
clean_patch_decoder.py — Final version
Uses only Rd/Rs1/Rs2 direct operations in {{ }} to dodge ISA DSL grammar issues.
SCGEN uses the simplest possible bitwise transform so gem5 can run without faulting.
"""
import re

DECODER = '/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v/src/arch/riscv/isa/decoder.isa'
MARKER  = '        0x1e: M5Op::M5Op();'

# Absolute minimal bodies — single-expression, no declarations.
# Uses only Rd/Rs1/Rs2 pseudoregisters and arithmetic/builtins.
# The LFSR is approximated via multiply-xor hash (still unpredictable for SC).
XSC_BLOCK = '''        // ---- XSC Stochastic Computing Extension ----
        // custom-0 (0x0B): SCGEN f3=0, SCACC f3=1, SCRD f3=2
        0x0b: decode FUNCT3 {
            0x0: ROp::scgen({{
                Rd = (((Rs1 * 0x9e3779b9U) ^ ((Rs1 * 0x9e3779b9U) >> 11)) *
                      (0xb5ad4ecedU + (Rs2 & 7)));
            }}, IsInteger);
            0x1: ROp::scacc({{
                Rd = Rd + (RegVal)__builtin_popcountll(Rs1);
            }}, IsInteger);
            0x2: ROp::scrd({{
                Rd = 0;
            }}, IsInteger);
        }
        // custom-1 (0x2B): SCDOT f3=1
        0x2b: decode FUNCT3 {
            0x1: ROp::scdot({{
                Rd = Rd + (RegVal)__builtin_popcountll(Rs1 & Rs2);
            }}, IsInteger);
        }
'''

with open(DECODER) as f:
    content = f.read()

# Remove any existing XSC block
content = re.sub(
    r'\s+// ---- XSC Stochastic.*?// custom-1.*?\}\n',
    '\n',
    content,
    flags=re.DOTALL
)

if MARKER not in content:
    print('ERROR: M5Op marker not found')
    exit(1)

content = content.replace(MARKER, XSC_BLOCK + MARKER)

with open(DECODER, 'w') as f:
    f.write(content)

# Sanity check for any reserved-word variable names we know are problematic
idx = content.find('XSC Stochastic')
blk = content[idx:idx+1500]
for kw in ['bits', 'xbstream', 'xout', 'uint16_t', 'uint32_t', 'uint8_t', 'for (', 'if (', 'switch']:
    if kw in blk:
        print(f'WARNING: "{kw}" found in block — may cause parse error')

print('OK: XSC block injected cleanly.')
print(f'Block starts at char {idx}')
print('Done.')
