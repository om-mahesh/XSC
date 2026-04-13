#!/usr/bin/env python3
"""Nuclear clean: restore decoder from backup, then inject correctly assigned custom opcodes."""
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

# Step 2: inject minimal XSC block Using 0x02 and 0x0A for OPPOCODE5 cases!
# 0x02 corresponds to 0x0B (custom-0): 00010 11
# 0x0A corresponds to 0x2B (custom-1): 01010 11
XSC_BLOCK = '''        // ---- XSC Stochastic Computing Extension ----
        0x02: decode FUNCT3 {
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
        0x0a: decode FUNCT3 {
            0x1: ROp::scdot({{
                Rd = Rd + (RegVal)__builtin_popcountll(Rs1 & Rs2);
            }}, IsInteger);
        }
'''

assert MARKER in content
content = content.replace(MARKER, XSC_BLOCK + MARKER)

with open(DECODER, 'w') as f:
    f.write(content)

print('XSC block injected successfully.')
