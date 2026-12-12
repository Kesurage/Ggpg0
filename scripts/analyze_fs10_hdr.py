#!/usr/bin/env python3
"""fs10 analysis: find ComputeCapsFromD3D HDR decision in our libshaderapidx9.so.

Goal: confirm which CheckDeviceFormat calls feed bSupportsFloatHDR /
bSupportsIntegerHDR, and verify that with SupportInt16Format=0 (patch B
reverted) the engine selects m_MaxHDRType=NONE (8-bit lightmaps) — the
fs1/stock path the user's eyes already validated.
"""
import struct
import subprocess
import sys

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

PATH = '/home/z/my-project/work/fs8-tree/lib/arm64-v8a/libshaderapidx9.so'
data = open(PATH, 'rb').read()
e = Elf(bytearray(data))
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

# 1. GOT slot for CheckDeviceFormat
out = subprocess.run(['readelf', '-W', '-r', PATH], capture_output=True, text=True).stdout
slot = None
for L in out.splitlines():
    if 'CheckDeviceFormat' in L and 'JUMP_SLOT' in L:
        slot = int(L.split()[0], 16)
print('CheckDeviceFormat GOT slot:', hex(slot))

# 2. find PLT stub for that slot (adrp x16 + ldr x17 [+add] + br)
stub = None
for va in range(0xbe1b0, 0xbe1b0 + 0x13c0, 4):
    try:
        o = e.va_to_offset(va)
    except Exception:
        continue
    w1 = struct.unpack('<I', data[o:o + 4])[0]
    if (w1 >> 24) & 0x9F != 0x90:
        continue
    immlo = (w1 >> 29) & 3
    immhi = (w1 >> 5) & 0x7FFFF
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= (1 << 21)
    page = (va & ~0xFFF) + (imm << 12)
    for w2o in (o + 4, o + 8, o + 12):
        w2 = struct.unpack('<I', data[w2o:w2o + 4])[0]
        if (w2 & 0xFFC00000) == 0xF9400000:  # ldr x_, [x_, #imm]
            imm12 = ((w2 >> 10) & 0xFFF) * 8
            if page + imm12 == slot:
                stub = va & ~0xF
                break
    if stub:
        break
print('PLT stub:', hex(stub) if stub else None)
assert stub is not None

# 3. find all BL to stub; print the args at each call site
calls = []
for i in range(0, len(data) - 4, 4):
    w = struct.unpack('<I', data[i:i + 4])[0]
    if (w & 0xFC000000) == 0x94000000:
        imm = w & 0x3FFFFFF
        if imm & (1 << 25):
            imm -= (1 << 26)
        for (fo, vv, fs) in e.loads:
            if fo <= i < fo + fs:
                pc = vv + (i - fo)
                if pc + (imm << 2) == stub:
                    calls.append(pc)
print('call sites of CheckDeviceFormat:', [hex(c) for c in calls])

# 4. for each call, walk back to find the immediate loads (movz w?, #fmt)
#    formats of interest: A16B16G16R16F=18, A16B16G16R16=19, A32B32G32R32F=21
for c in calls:
    start = c - 0x40
    o = e.va_to_offset(start)
    fmt = usages = None
    for i in md.disasm(data[o:o + 0x40], start):
        if i.mnemonic in ('mov', 'movz') and i.op_str.startswith('w'):
            try:
                v = int(i.op_str.split('#')[-1], 0)
            except ValueError:
                continue
            if v in (18, 19, 21, 20):
                fmt = v
    print(f'call at {hex(c)}: checkfmt={fmt}')
