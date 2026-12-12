#!/usr/bin/env python3
"""fs12 recon: find the float-HDR post pipeline in the FORK's libclient.so.

Goals:
1. Locate the compiled HDR_TYPE_FLOAT case of CViewRender::RenderPostProcessing
   (upstream viewpostprocess.cpp): the `mat_dynamic_tonemapping` tests and the
   `g_HDR_HistogramSystem.Update()` call inside it, plus SetToneMapScale(0.023/avg).
2. Locate the fork's own `P2_ANDROID_EXPOSURE` logging site (custom code — its
   structure tells us what the fork changed about exposure).
3. Find the owner of the `engine.log` filename string for the log-capture fix.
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

def find_str(s):
    b = s.encode() + b'\x00'
    idx = data.find(b)
    offs = []
    while idx != -1 and len(offs) < 8:
        offs.append(idx)
        idx = data.find(b, idx + 1)
    return [e.off_to_va(o) if hasattr(e, 'off_to_va') else None for o in offs], offs

def off_to_va(off):
    for (fo, vv, fs) in e.loads:
        if fo <= off < fo + fs:
            return vv + (off - fo)
    return None

for s in ('P2_ANDROID_EXPOSURE', 'mat_dynamic_tonemapping', 'mat_autoexposure_max',
          'dev/floattoscreen_combine', 'engine.log', 'mat_hdr_tonemapscale',
          'SetGoalToneMappingScale', 'UpdateLuminanceRanges'):
    offs = []
    idx = data.find(s.encode() + b'\x00')
    while idx != -1 and len(offs) < 5:
        offs.append(idx)
        idx = data.find(s.encode() + b'\x00', idx + 1)
    vas = [hex(off_to_va(o) or 0) for o in offs]
    print(f'{s!r}: {len(offs)} occurrences at file-offs {[hex(o) for o in offs]} va {vas}')
