#!/usr/bin/env python3
"""Find how libstudiorender decides compressed VVDs are unusable.

Strategy: locate the two error strings in .rodata, find the ADRP/ADD pairs
that materialize their addresses, disassemble backwards from those call
sites to understand the condition, and — most important — find whether the
check consults a command-line parm (FindParm) or a ConVar, so we know if
`-no_compressed_vvds` on the argv actually flips it.
"""
import struct
import sys

from capstone import CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from elftools.elf.elffile import ELFFile

LIB = '/home/z/my-project/work/gb8src/Portal 2 Goldberg_src/lib/arm64-v8a/libstudiorender.so'

data = open(LIB, 'rb').read()
elf = ELFFile(open(LIB, 'rb'))

# section headers -> file offsets
secs = []
for s in elf.iter_sections():
    if s['sh_addr']:
        secs.append((s['sh_addr'], s.data_file_offset if hasattr(s, 'data_file_offset') else s['sh_offset'], s['sh_size'], s.name))

def vaddr_of(off):
    for addr, soff, size, name in secs:
        if soff <= off < soff + size:
            return addr + (off - soff), name
    return None, None

def file_off_of(vaddr):
    for addr, soff, size, name in secs:
        if addr <= vaddr < addr + size:
            return soff + (vaddr - addr), name
    return None, None

targets = []
for s in [b'ERROR: model verts have been compressed, cannot render!', b"ERROR: model verts have been compressed or you don't have them in memory"]:
    i = data.find(s)
    va, sec = vaddr_of(i)
    targets.append((s.decode()[:60], va))
    print(f'string at file {hex(i)} -> vaddr {hex(va)} ({sec})')

# find all ADRP+ADD (and ADRP+LDR) pairs that produce these vaddrs
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = False

xrefs = {t[1]: [] for t in targets}
for addr, soff, size, name in secs:
    if name not in ('.text', '.plt'):
        continue
    code = data[soff:soff + size]
    # ADRP imm pairs: scan instruction-aligned dwords, track adrp per register
    adrp_map = {}
    insns = md.disasm(code, addr)
    for insn in insns:
        m = insn.mnemonic
        if m == 'adrp':
            ops = insn.op_str.split(', ')
            if len(ops) == 2:
                try:
                    adrp_map[ops[0]] = int(ops[1], 0)
                except ValueError:
                    pass
        elif m == 'add':
            ops = insn.op_str.split(', ')
            if len(ops) == 3 and ops[1] in adrp_map:
                try:
                    val = adrp_map[ops[1]] + int(ops[2].replace('#', ''), 0)
                    for tgt in xrefs:
                        if val == tgt:
                            xrefs[tgt].append(insn.address)
                except ValueError:
                    pass
        elif m == 'ldr':
            # ADRP+LDR (literal) rarely targets strings; skip
            pass

for s, va in targets:
    print(f'\n=== "{s}" @ {hex(va)}: {len(xrefs[va])} xrefs')
    for a in xrefs[va][:6]:
        print('   call site near', hex(a))

