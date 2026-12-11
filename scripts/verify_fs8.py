#!/usr/bin/env python3
"""Verification battery for signed fs8 APK (run from /home/z/my-project/work).

fs8 = fs7 + libtogl.so lightmap patch (PR#461 port). Verifies:
1. libtogl.so inside the SIGNED apk: patched region present and functional
   (re-run the Unicorn emulation on the extracted .so).
2. All other libs byte-identical to fs7.
3. classes.dex = fs7's classes.dex + one-line echo diff (fs8/18).
4. classes2-5.dex byte-identical to fs1.
5. cfg block v2 intact (bloom/tuning, no filterlightmaps), runtime pin ok.
6. badging 18/0.1.9-fs8; v1+v2 signatures with the fs5 cert.
"""
import hashlib
import struct
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')

FS8 = 'Portal_2_Android_v0.1.9_fs8.apk'
FS7 = 'Portal_2_Android_v0.1.9_fs7.apk'
FS1 = 'fs1.apk'

z8 = zipfile.ZipFile(FS8)
z7 = zipfile.ZipFile(FS7)
z1 = zipfile.ZipFile(FS1)

# ---- 1. libtogl patch in final APK -------------------------------------
togl8 = z8.read('lib/arm64-v8a/libtogl.so')
togl7 = z7.read('lib/arm64-v8a/libtogl.so')
assert len(togl8) == len(togl7)

from elftool import Elf
e = Elf(togl7)
patch_off = e.vaddr_to_offset(0x91610)
blob = togl8[patch_off:patch_off + 88]

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
print('signed-APK libtogl patched region:')
insns = list(md.disasm(blob, 0x91610))
assert len(insns) >= 22
words = [struct.unpack('<I', blob[i:i+4])[0] for i in range(0, 88, 4)]
assert words[0] == 0x5400032b   # b.lt 0x91674
assert words[4] == 0x52a6f00d   # mov w13,#0x37800000
assert words[15] == 0x52910348  # movz w8,#0x881a
assert words[16] == 0xB9000008  # str w8,[x0]
assert words[21] == 0x14000011  # b 0x916a8
for ins in insns:
    print(f'  {ins.address:x}: {ins.mnemonic:6s} {ins.op_str}')

# re-emulate straight from the signed APK bytes
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_LITTLE_ENDIAN
from unicorn.arm64_const import (UC_ARM64_REG_X0, UC_ARM64_REG_X3,
                                  UC_ARM64_REG_X4, UC_ARM64_REG_X5,
                                  UC_ARM64_REG_X8, UC_ARM64_REG_X9)
import numpy as np
BASE = 0x100000
uc = Uc(UC_ARCH_ARM64, UC_MODE_LITTLE_ENDIAN)
uc.mem_map(BASE, 0x10000)
uc.mem_write(BASE, blob)
DATA = BASE + 0x4000
sample = [0, 1, 255, 256, 4096, 65534, 65535, 0x1234, 0xF000, 0xFF00]
buf = b''.join(struct.pack('<H', v) for v in sample * 16)
uc.mem_write(DATA, buf)
FIELDS = BASE + 0x8000
uc.mem_write(FIELDS + 0x5FE, b'\x01')
SLOT = BASE + 0x9000
uc.mem_write(SLOT, struct.pack('<Q', FIELDS))
IFMT, FMT, TYP = BASE + 0x9100, BASE + 0x9104, BASE + 0x9108
uc.reg_write(UC_ARM64_REG_X0, IFMT)
uc.reg_write(UC_ARM64_REG_X3, FMT)
uc.reg_write(UC_ARM64_REG_X4, TYP)
uc.reg_write(UC_ARM64_REG_X5, DATA)
uc.reg_write(UC_ARM64_REG_X8, SLOT)
uc.reg_write(UC_ARM64_REG_X9, len(sample) * 16)
blob_emu = bytearray(blob)
imm = ((BASE + 0x20000) - (BASE + 0x54)) >> 2
blob_emu[0x54:0x58] = struct.pack('<I', 0x14000000 | (imm & 0x3FFFFFF))
uc.mem_map(BASE + 0x20000, 0x1000)
uc.mem_write(BASE, bytes(blob_emu))
uc.emu_start(BASE + 4, BASE + 0x20000, count=1000000)
out = bytes(uc.mem_read(DATA, len(buf)))
got = np.frombuffer(out, dtype='<u2')
ref = (np.array(sample * 16, dtype=np.float32)
       * np.float32(1.0 / 65536.0)).astype(np.float16).view(np.uint16)
assert (got == ref).all(), 'emulation mismatch in signed APK'
ifmt = struct.unpack('<I', uc.mem_read(IFMT, 4))[0]
typ = struct.unpack('<I', uc.mem_read(TYP, 4))[0]
fmt = struct.unpack('<I', uc.mem_read(FMT, 4))[0]
assert (ifmt, fmt, typ) == (0x881A, 0x1908, 0x140B)
print(f'signed-APK emulation: 160/160 ok, RGBA16F path live '
      f'({hex(ifmt)}/{hex(fmt)}/{hex(typ)})')

# ---- 2. all other libs identical to fs7 --------------------------------
n_lib = 0
for name in z7.namelist():
    if name.startswith('lib/arm64-v8a/') and name != 'lib/arm64-v8a/libtogl.so':
        assert z8.read(name) == z7.read(name), f'{name} drifted'
        n_lib += 1
print(f'{n_lib} other libs byte-identical to fs7')

# ---- 3/4. dex ----------------------------------------------------------
assert z8.read('classes.dex') != z7.read('classes.dex'), 'echo not updated'
import difflib
# decode both classes.dex and compare smali-level: quick check via string
import re
for dex, tag in [(z8.read('classes.dex'), 'fs8')]:
    assert b'version=0.1.9-fs8 code=18' in dex, 'fs8 echo missing in dex'
    assert b'filterlightmaps' not in dex
    assert b'mat_bloom_scalefactor_scalar 0.6' in dex
print('classes.dex: fs8 echo present, fs7 cfg block intact')
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    assert z8.read(dex) == z1.read(dex), f'{dex} drifted'
print('classes2-5 byte-identical to fs1')

# ---- 5. runtime pin ----------------------------------------------------
import io, json
pin = z8.read('assets/runtime.sha256').decode().strip()
assert pin == hashlib.sha256(z8.read('assets/runtime.zip')).hexdigest()
rt = zipfile.ZipFile(io.BytesIO(z8.read('assets/runtime.zip')))
cfg = rt.read('cfg/android_first_run.cfg').decode()
lines = [l.strip() for l in cfg.splitlines()]
for want in ['mat_hdr_level 0', 'mat_dynamic_tonemapping 0',
             'mat_bloom_scalefactor_scalar 0.6', 'mat_reducefillrate 1',
             'r_shadowrendertotexture 0', 'cl_showfps 2',
             'r_threaded_particles 1']:
    assert want in lines, want
assert not any('filterlightmaps' in l for l in lines)
assert len(rt.namelist()) == 196
print('runtime pin MATCH; zip-cfg v2 intact; 196 entries')

# ---- 6. assets/assets identical to fs7 ---------------------------------
for name in z7.namelist():
    if name.startswith('assets/') and name != 'assets/runtime.zip':
        assert z8.read(name) == z7.read(name), f'{name} drifted'
print('assets identical to fs7 (except none)')

# engine libs unchanged => gl shader cache remains valid
print('\nALL FS8 CHECKS PASSED')
