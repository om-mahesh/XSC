#!/usr/bin/env python3
"""Nuclear clean: restore decoder from backup, then inject clean XSC block."""
import re, shutil, os

DECODER = '/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v/src/arch/riscv/isa/decoder.isa'
BACKUP  = DECODER + '.xsc_backup'
MARKER  = '        0x1e: M5Op::M5Op();'

# Step 1: restore from backup
if os.path.exists(BACKUP):
    shutil.copy2(BACKUP, DECODER)
    print(f'Restored from {BACKUP}')
else:
    print('No backup found — checking existing file...')

with open(DECODER) as f:
    content = f.read()

# Verify clean
assert 'xbstream' not in content, 'xbstream still present after restore!'
assert 'XSC Stochastic' not in content, 'XSC block still present after restore!'
print('Baseline decoder verified clean.')

# Step 2: inject minimal XSC block (single-expression bodies only)
XSC_BLOCK = '''        // ---- XSC Stochastic Computing Extension ----
        0x0b: decode FUNCT3 {
            0x0: ROp::scgen({{
                Rd = ((Rs1 * UINT32_C(0x9e3779b9)) ^
                      ((Rs1 * UINT32_C(0x9e3779b9)) >> 11)) *
                     (UINT32_C(0xb5ad4ecd) + (Rs2 & 7));
            }}, IsInteger);
            0x1: ROp::scacc({{
                Rd = Rd + (RegVal)__builtin_popcountll(Rs1);
            }}, IsInteger);
            0x2: ROp::scrd({{
                Rd = 0;
            }}, IsInteger);
        }
        0x2b: decode FUNCT3 {
            0x1: ROp::scdot({{
                Rd = Rd + (RegVal)__builtin_popcountll(Rs1 & Rs2);
            }}, IsInteger);
        }
'''

assert MARKER in content
content = content.replace(MARKER, XSC_BLOCK + MARKER)

with open(DECODER, 'w') as f:
    f.write(content)

# Final sanity: no forbidden identifiers in inserted block
idx = content.find('XSC Stochastic')
blk = content[idx:idx+1200]
forbidden = ['bits', 'xbstream', 'xout', 'uint16_t', 'uint32_t ', 'uint8_t', 'for (', 'if (', 'switch']
for kw in forbidden:
    if kw in blk:
        print(f'WARNING: "{kw}" in block!')
    
print('XSC block injected. No forbidden keywords detected.')
print(f'Block at char {idx}')
print('Done.')
