#!/usr/bin/env python3
"""fs11 recon: find the compiled HDR decision in our libshaderapidx9.so.

Upstream logic (shaderdevicedx8.cpp, ComputeCapsFromD3D):

  bool bSupportsIntegerHDR = PS2.0 && VS2.0 && bSupportsInteger16Textures && SRGB;
  bool bSupportsFloatHDR   = m_SupportsShaderModel_3_0 && bSupportsFloat16Textures
                             && bSupportsFloat16RenderTargets && SRGB && !X360;
  m_MaxHDRType = NONE;
  if (bSupportsFloatHDR) m_MaxHDRType = FLOAT;
  else if (bSupportsIntegerHDR) m_MaxHDRType = INTEGER;

  if (bSupportsFloatHDR && mat_hdr_level.GetInt() == 3) m_HDRType = FLOAT;
  else if (bSupportsIntegerHDR) m_HDRType = INTEGER;
  else m_HDRType = NONE;

m_SupportsShaderModel_3_0 is slammed false when IsOpenGL() is a compile-time
constant, so in the shipped binary the float terms may be folded away
entirely. This script finds what actually exists:

1. the CheckDeviceFormat calls with D3DFMT_A16B16G16R16F (18) -- filter (2)
   and RT|BLEND (2) probes -- plus the A16B16G16R16 (19) probes;
2. the stores of m_MaxHDRType/m_HDRType (enum stores of 1/2) near those;
3. whether a `mat_hdr_level == 3` compare survived near the HDRType store.

Addresses come from the fs10 tree (binary identical to fs9's libshaderapidx9).
"""
import struct
import subprocess
import sys

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

PATH = '/home/z/my-project/work/fs10-tree/lib/arm64-v8a/libshaderapidx9.so'
data = open(PATH, 'rb').read()
e = Elf(bytearray(data))
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

out = subprocess.run(['readelf', '-W', '-r', PATH], capture_output=True, text=True).stdout
slots = {}
for L in out.splitlines():
    if 'JUMP_SLOT' in L and 'CheckDeviceFormat' in L:
        slots['CheckDeviceFormat'] = int(L.split()[0], 16)
    if 'JUMP_SLOT' in L and 'GetDeviceCaps' in L and 'IDirect3D9' in L:
        slots['GetDeviceCaps'] = int(L.split()[0], 16)
print('slots:', {k: hex(v) for k, v in slots.items()})


def find_plt_stub(slot):
    for va in range(0xbe1b0, 0xbe1b0 + 0x2000, 4):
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
            if (w2 & 0xFFC00000) == 0xF9400000:
                if page + (((w2 >> 10) & 0xFFF) * 8) == slot:
                    return va & ~0xF
    return None


stubs = {k: find_plt_stub(v) for k, v in slots.items()}
print('plt stubs:', {k: hex(v) for k, v in stubs.items() if v})


def call_sites(stub):
    sites = []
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
                        sites.append(pc)
    return sites


for name, stub in stubs.items():
    if not stub:
        continue
    sites = call_sites(stub)
    print(f'\n{name}: {len(sites)} call sites: {[hex(x) for x in sites]}')
    for c in sites:
        # walk back 0x30 bytes for immediate format/usage loads
        o = e.va_to_offset(c - 0x30)
        fmt = None
        for i in md.disasm(data[o:o + 0x30], c - 0x30):
            if i.mnemonic in ('mov', 'movz') and i.op_str.startswith('w'):
                try:
                    v = int(i.op_str.split('#')[-1], 0)
                except ValueError:
                    continue
                # formats: A16B16G16R16F=18, A16B16G16R16=19; usages: FILTER=2,
                # RT=1|BLENDING=0x20(?), QUERY_FILTER=0x40000 etc.
                if v in (18, 19, 21):
                    fmt = (fmt or []) or []
                    fmt.append((i.address, v))
        print(f'  {hex(c)}: fmt imm {fmt}')
