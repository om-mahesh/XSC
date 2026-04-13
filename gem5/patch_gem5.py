#!/usr/bin/env python3
"""
patch_gem5.py — Patches fuzzy_risc_v gem5 source tree to add XSC instructions.

What it does:
  1. Patches src/arch/riscv/isa/decoder.isa — adds custom-0/custom-1 opcode blocks
  2. Copies xsc.hh / xsc.cc into src/arch/riscv/insts/
  3. Patches src/arch/riscv/insts/SConscript — registers xsc.cc for compilation

Run once: python3 patch_gem5.py
To undo:  python3 patch_gem5.py --undo
"""

import sys
import os
import shutil

GEM5_ROOT  = '/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v'
XSC_SRC    = '/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/gem5'
DECODER    = f'{GEM5_ROOT}/src/arch/riscv/isa/decoder.isa'
INSTS_DIR  = f'{GEM5_ROOT}/src/arch/riscv/insts'
SCONSCRIPT = f'{INSTS_DIR}/SConscript'

# ------------------------------------------------------------------
# Decoder patch: inject before the M5Op / closing lines
# ------------------------------------------------------------------
DECODER_MARKER = '        0x1e: M5Op::M5Op();'

DECODER_INJECT = '''\
        // ---- XSC Stochastic Computing Extension ----
        // custom-0 (0x0B): SCGEN (funct3=0), SCACC (funct3=1), SCRD (funct3=2)
        0x0b: decode FUNCT3 {
            0x0: ScGen::scgen({{
                Rd = scgen_generate((uint16_t)(Rs1 & 0xFFFF), (uint8_t)(Rs2 & 0x7));
            }});
            0x1: ScAcc::scacc({{
                Rd = Rd + __builtin_popcount(Rs1);
            }});
            0x2: ScRd::scrd({{
                Rd = (uint32_t)0;  // Functional model only — Python extracts via stats
            }});
        }
        // custom-1 (0x2B): SCDOT (funct3=1)
        0x2b: decode FUNCT3 {
            0x1: ScDot::scdot({{
                uint32_t andval = Rs1 & Rs2;
                Rd = Rd + __builtin_popcount(andval);
            }});
        }
'''

# ------------------------------------------------------------------
# SConscript patch: add xsc.cc to Source list
# ------------------------------------------------------------------
SCONSCRIPT_MARKER = "Source('standard.cc')"
SCONSCRIPT_INJECT = "\nSource('xsc.cc')"

# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
BACKUP_SUFFIX = '.xsc_backup'

def backup(path):
    bak = path + BACKUP_SUFFIX
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        print(f'  Backed up {path}')

def restore(path):
    bak = path + BACKUP_SUFFIX
    if os.path.exists(bak):
        shutil.copy2(bak, path)
        os.remove(bak)
        print(f'  Restored {path}')

def patch_decoder():
    with open(DECODER) as f:
        content = f.read()
    if DECODER_MARKER not in content:
        print('  decoder.isa: marker not found, skipping')
        return
    if 'XSC Stochastic' in content:
        print('  decoder.isa: already patched')
        return
    backup(DECODER)
    content = content.replace(DECODER_MARKER, DECODER_INJECT + DECODER_MARKER)
    with open(DECODER, 'w') as f:
        f.write(content)
    print('  decoder.isa: patched OK')

def patch_sconscript():
    with open(SCONSCRIPT) as f:
        content = f.read()
    if "Source('xsc.cc')" in content:
        print('  SConscript: already patched')
        return
    if SCONSCRIPT_MARKER not in content:
        print('  SConscript: marker not found — adding at end')
        backup(SCONSCRIPT)
        content += "\nSource('xsc.cc')\n"
    else:
        backup(SCONSCRIPT)
        content = content.replace(SCONSCRIPT_MARKER,
                                  SCONSCRIPT_MARKER + SCONSCRIPT_INJECT)
    with open(SCONSCRIPT, 'w') as f:
        f.write(content)
    print('  SConscript: patched OK')

def copy_sources():
    for fname in ('xsc.hh', 'xsc.cc'):
        src = f'{XSC_SRC}/{fname}'
        dst = f'{INSTS_DIR}/{fname}'
        shutil.copy2(src, dst)
        print(f'  Copied {fname} -> {INSTS_DIR}/')

def do_patch():
    print('[1/3] Patching decoder.isa ...')
    patch_decoder()
    print('[2/3] Copying xsc.hh / xsc.cc ...')
    copy_sources()
    print('[3/3] Patching SConscript ...')
    patch_sconscript()
    print('\nDone! Now rebuild gem5:')
    print(f'  cd {GEM5_ROOT}')
    print('  python3 `which scons` build/RISCV/gem5.opt -j$(nproc) 2>&1 | tail -5')

def do_undo():
    print('[1/3] Restoring decoder.isa ...')
    restore(DECODER)
    print('[2/3] Restoring SConscript ...')
    restore(SCONSCRIPT)
    print('[3/3] Removing copied sources ...')
    for fname in ('xsc.hh', 'xsc.cc'):
        dst = f'{INSTS_DIR}/{fname}'
        if os.path.exists(dst):
            os.remove(dst)
            print(f'  Removed {dst}')
    print('\nUndo complete.')

if __name__ == '__main__':
    if '--undo' in sys.argv:
        do_undo()
    else:
        do_patch()
