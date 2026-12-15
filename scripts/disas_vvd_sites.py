#!/usr/bin/env python3
"""Disassemble around the compressed-VVD error sites in libstudiorender to find
the gating condition (FindParm? ConVar? mdl flag?)."""
import struct

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

LIB = '/home/z/my-project/work/gb8src/Portal 2 Goldberg_src/lib/arm64-v8a/libstudiorender.so'
data = open(LIB, 'rb').read()
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

SITES = [0x5444c, 0x5615c, 0x695fc, 0x69cbc, 0x6b3e8, 0x6c328, 0x6d1c8, 0x70a90]

for site in SITES[:3]:
    print(f'\n========== site {hex(site)} ==========')
    start = site - 0x60
    code = data[start:site + 0x10]
    for insn in md.disasm(code, start):
        print(f'  {insn.address:#x}: {insn.mnemonic:8s} {insn.op_str}')
