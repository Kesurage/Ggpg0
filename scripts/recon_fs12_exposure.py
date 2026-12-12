#!/usr/bin/env python3
"""fs12 recon part 2: decode the fork's exposure system in libclient.so.

The fork ships a custom 'P2_ANDROID_EXPOSURE' subsystem (upstream has no such
strings). Strings found:
  - 'P2_ANDROID_EXPOSURE state map=%s auto=%d dynamic=%d fullbright=%d
      hdrLevel=%d hardwareHDR=%d activeHDR=%d'
  - 'P2_ANDROID_EXPOSURE async map=%s current=%.3f target=%.3f range=%.3f..%.3f
      brightness=%.2f'
  - 'P2_ANDROID_EXPOSURE reset map=%s reason=%s current=%.3f time=%.3f
      simulation=%.3f'
  - 'P2_ANDROID_EXPOSURE async readback check: sampled=%d clear=%d gamma=%.2f'
  - two 'async ... failed; calibration unavailable' variants

'async readback' + 'sampled=%d clear=%d' = the fork replaces the occlusion-query
histogram with a GPU->CPU PIXEL READBACK for exposure. On a tiled renderer
(Mali) a per-frame glReadPixels-style stall is EXACTLY a 5x-frame-time event.
The exposure it computes is then clamped by its own range (target/low/high)
and applied every frame -> if calibration defaults are wrong for float HDR,
shadows crush dark.

Plan here: find the code behind these strings — the cvars it reads, the
call sites, and where it clamps/applies the scale. Then decide the minimal
patch: disable the async readback path (fall to static authored exposure)
while keeping the float pipeline intact.
"""
import struct
import subprocess
import sys

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

LIB = '/home/z/my-project/work/fs11-tree/lib/arm64-v8a/libclient.so'
data = open(LIB, 'rb').read()
e = Elf(bytearray(data))
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)


def off_to_va(off):
    for (fo, vv, fs) in e.loads:
        if fo <= off < fo + fs:
            return vv + (off - fo)
    return None


def va_to_off(va):
    return e.va_to_offset(va)


def find_all(s):
    b = s.encode() if s.endswith('\x00') else s.encode() + b'\x00'
    out, idx = [], data.find(b)
    while idx != -1:
        out.append(idx)
        idx = data.find(b, idx + 1)
    return out


# 1. string addresses
for s in ('P2_ANDROID_EXPOSURE state', 'P2_ANDROID_EXPOSURE async map',
          'P2_ANDROID_EXPOSURE reset', 'P2_ANDROID_EXPOSURE async readback check',
          'P2_ANDROID_EXPOSURE: async submission failed',
          'P2_ANDROID_EXPOSURE: async readback failed'):
    offs = find_all(s)
    for o in offs:
        print(f'{s[:40]!r}: file {o:#x} va {off_to_va(o) and hex(off_to_va(o))}')

# 2. adrp+add pairs referencing each string -> call sites
print('\n--- xrefs (adrp/add pairs) ---')
targets = {}
for s in ('P2_ANDROID_EXPOSURE state', 'P2_ANDROID_EXPOSURE async map',
          'P2_ANDROID_EXPOSURE reset', 'P2_ANDROID_EXPOSURE async readback check'):
    for o in find_all(s):
        va = off_to_va(o)
        if va:
            targets[va & ~0xFFF] = targets.get(va & ~0xFFF, [])
            targets[va & ~0xFFF].append((va & 0xFFF, s[:30]))

# scan whole .text for adrp to the string pages, then add with matching imm
for off in range(0, len(data) - 8, 4):
    w = struct.unpack('<I', data[off:off + 4])[0]
    if (w >> 24) & 0x9F != 0x90:
        continue
    va = off_to_va(off)
    if va is None:
        continue
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7FFFF
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= (1 << 21)
    page = (va & ~0xFFF) + (imm << 12)
    if page not in targets:
        continue
    rd = w & 0x1F
    w2 = struct.unpack('<I', data[off + 4:off + 8])[0]
    if (w2 & 0xFF800000) != 0x91000000:
        continue
    imm12 = (w2 >> 10) & 0xFFF
    rd2 = w2 & 0x1F
    if rd2 != rd:
        continue
    tva = page + imm12
    for (lo, s) in targets[page]:
        if page + lo == tva:
            print(f'xref to {s!r} at va {va:#x}')
