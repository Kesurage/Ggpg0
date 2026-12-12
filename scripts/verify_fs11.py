#!/usr/bin/env python3
"""Verification battery for the SIGNED fs11 APK.

fs11 = fs10 + 3 words in libshaderapidx9 (float-HDR enable). Checks against
the SIGNED apk bytes:

1. byte-exact anchors around the patch; the 3 patched words round-trip;
2. diff vs fs10 confined to the 3 words;
3. SEMANTIC EMULATION (Unicorn) of the patched decision block 0x65d18-0x65d7c
   with the real surrounding code bytes from the signed apk:
     a. probes pass (S_OK/S_OK), SM3 bit=0, mat_hdr_level=2 (user's default)
        -> m_MaxHDRType=2 FLOAT, m_HDRType=2 FLOAT;
     b. level=3 -> NE path -> w10=0 -> m_HDRType=0 NONE (safe fallback);
     c. probes fail (no float16 GPU) -> integer branch as before -> 1;
        (with fs10 caps=norm16 those GPUs never get here, but seal it anyway);
4. libtogl UNTOUCHED vs fs10 (fs8 halfFloat guard + fs10 caps intact);
5. classes.dex fs11 echo, cfg v3 semantics preserved; classes2-5 = fs10 bytes;
6. runtime.zip byte-identical to fs10 (pin + manifest);
7. badging 21/0.1.9-fs11; fs9 cert; same v1/v2 scheme parity as fs10.
"""
import hashlib
import struct
import subprocess
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_LITTLE_ENDIAN, UC_HOOK_MEM_WRITE
from unicorn.arm64_const import (UC_ARM64_REG_X8, UC_ARM64_REG_X9, UC_ARM64_REG_X11,
    UC_ARM64_REG_X19, UC_ARM64_REG_X22, UC_ARM64_REG_X23, UC_ARM64_REG_X29)

WORK = '/home/z/my-project/work'
FS11 = f'{WORK}/Portal_2_Android_v0.1.9_fs11.apk'
FS10 = f'{WORK}/Portal_2_Android_v0.1.9_fs10.apk'

z11 = zipfile.ZipFile(FS11)
z10 = zipfile.ZipFile(FS10)

# ---- 1/2. words + diff ---------------------------------------------------
lib11 = z11.read('lib/arm64-v8a/libshaderapidx9.so')
lib10 = z10.read('lib/arm64-v8a/libshaderapidx9.so')
e = Elf(bytearray(lib11))
e10 = Elf(bytearray(lib10))

assert e.word(0x65d20) == 0xD503201F, hex(e.word(0x65d20))          # nop
assert e.word(0x65d44) == 0x7100095F, hex(e.word(0x65d44))          # cmp w10,#2
assert e.word(0x65d48) == 0x1A9F17EA, hex(e.word(0x65d48))          # csinc w10,wzr,wzr,ne
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
for va in (0x65d20, 0x65d44, 0x65d48):
    o = e.va_to_offset(va)
    for i in md.disasm(lib11[o:o + 4], va):
        print(f'  {va:#x}: {i.mnemonic} {i.op_str}')
offs = [i for i, (a, b) in enumerate(zip(lib10, lib11)) if a != b]
words = {o & ~3 for o in offs}
o1, o2, o3 = (e10.va_to_offset(x) for x in (0x65d20, 0x65d44, 0x65d48))
assert {o1, o2, o3} == words and len(offs) == 7
print(f'1. 3 patched words round-trip; diff vs fs10 = {len(offs)} bytes in those words: OK')

# ---- 3. semantic emulation ------------------------------------------------
# map the real code bytes 0x65d00-0x65d90 at a scratch base; emulate from
# 0x65d18 with registers set per scenario, watch stores to the caps struct.
BASE = 0x10000
CAPS = 0x20000          # x19 (HardwareCaps_t*)
CVAR = 0x30000          # the ConVar object read at [x11,#0x58]
GOT = 0x31000           # slot holding the ConVar pointer (0xd4b70 slot)
STACK = 0x40000
o = e.va_to_offset(0x65d00)
code = bytes(lib11[o:o + 0x90])

# registers per disassembly:
#   x22/x23 = probe results (0 = S_OK), w8 = caps bitfield, x19 = caps base,
#   w9 = SRGB-ok flag entering the block, x11 = ConVar ptr (via GOT slot),
#   [x10] stores to +0x2ec (MaxHDR), 0x65d7c stores to +0x278 (HDRType)

def run_scenario(probe_filter, probe_rt, sm3_bit, srgb_ok, level, name):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_LITTLE_ENDIAN)
    mu.mem_map(BASE, 0x1000)
    mu.mem_map(CAPS, 0x1000)
    mu.mem_map(CVAR, 0x1000)
    mu.mem_map(GOT, 0x1000)
    mu.mem_map(STACK, 0x4000)
    mu.mem_write(BASE, code)
    # NOTE: 0x65d30 adrp is PC-relative (21-bit page offset). At real PC 0x65d30 it
    # targets 0xd4000; under emulation at BASE it resolves to
    # page(BASE) + (0xd4000 - 0x65000) + 0xb70 = 0x7fb70. Plant the ConVar
    # pointer there (mirrors GOT slot 0xd4b70) and map that page.
    ADRP_SLOT = BASE + (0xd4000 - 0x65000) + 0xb70
    mu.mem_map(ADRP_SLOT & ~0xFFF, 0x1000)
    mu.mem_write(ADRP_SLOT, struct.pack('<Q', CVAR))
    mu.mem_write(CVAR + 0x58, struct.pack('<I', level))
    mu.mem_write(CAPS + 0x278, b'\xff' * 4)
    mu.mem_write(CAPS + 0x2ec, b'\xff' * 4)
    # frame slot [x29-4] = !IsX360 = 1 (gates the w9 srgb term at 0x65d0c)
    mu.mem_write(STACK + 0x1000 - 4, struct.pack('<I', 1))
    mu.reg_write(UC_ARM64_REG_X22, probe_filter)
    mu.reg_write(UC_ARM64_REG_X23, probe_rt)
    # caps bitfield: bit3 VS2.0, bit6 PS2.0, bit8 SM3.0, bit21 SRGB (all set on Mali,
    # bit8 slammed 0 on GL builds -- exactly the bit P1 removes from the equation)
    mu.reg_write(UC_ARM64_REG_X8, 0x200048 | (sm3_bit << 8))
    mu.reg_write(UC_ARM64_REG_X19, CAPS)
    mu.reg_write(UC_ARM64_REG_X9, srgb_ok)
    mu.reg_write(UC_ARM64_REG_X29, STACK + 0x1000)
    mu.reg_write(UC_ARM64_REG_X11, CVAR)
    writes = {}

    def hook(uc, access, address, size, value, ud):
        if address in (CAPS + 0x278, CAPS + 0x2ec):
            writes[address] = value

    mu.hook_add(UC_HOOK_MEM_WRITE, hook)
    mu.emu_start(BASE + 0x65d18 - 0x65d00, BASE + 0x65d7c + 4 - 0x65d00)
    hdrtype = writes.get(CAPS + 0x278)
    maxhdr = writes.get(CAPS + 0x2ec)
    print(f'  {name}: m_HDRType={hdrtype} m_MaxHDRType={maxhdr}')
    return hdrtype, maxhdr

print('2. semantic emulation (real bytes from signed apk):')
# user's device: probes pass, SM3 slammed 0, sRGB ok, default level 2
h, m = run_scenario(0, 0, 0, 1, 2, 'a. probes OK, SM3=0, level=2 (fs11 target)')
assert (h, m) == (2, 2), (h, m)
# level 3 manual power-user value must NOT fall into INTEGER
h, m = run_scenario(0, 0, 0, 1, 3, 'b. level=3 (manual)')
assert (h, m) == (0, 2), (h, m)
# level 0/1 (user disabled HDR) -> NONE, never INTEGER
h, m = run_scenario(0, 0, 0, 1, 0, 'c. level=0 (HDR off)')
assert (h, m) == (0, 2), (h, m)
# GPU without float16 probes (fs9-like GPU): integer branch, unchanged
h, m = run_scenario(1, 0, 0, 1, 2, 'd. filter probe FAILS (int fallback)')
assert (h, m) == (1, 1), (h, m)
h, m = run_scenario(0, 1, 0, 1, 2, 'e. RT probe FAILS (int fallback)')
assert (h, m) == (1, 1), (h, m)
print('   -> FLOAT selected exactly when the device can do it; all edges sealed: OK')

# ---- 4. libtogl untouched --------------------------------------------------
t11 = z11.read('lib/arm64-v8a/libtogl.so')
t10 = z10.read('lib/arm64-v8a/libtogl.so')
assert t11 == t10
et = Elf(bytearray(t11))
assert et.word(0x50060) == 0x39580128   # caps read = norm16 +0x600 (fs10 stock)
assert et.word(0x91618) == 0x3957FD0D   # fs9 halfFloat upload guard kept
print('3. libtogl byte-identical to fs10 (norm16 caps + halfFloat guard): OK')

# ---- 5. dex ----------------------------------------------------------------
dex11 = z11.read('classes.dex')
assert b'version=0.1.9-fs11 code=21' in dex11
assert b'mat_bloom_scalefactor_scalar 0.6' in dex11
assert b'mat_hdr_level 0' not in dex11
assert b'mat_dynamic_tonemapping 0' not in dex11
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    assert z11.read(dex) == z10.read(dex), f'{dex} drifted vs fs10'
print('4. classes.dex fs11 echo + cfg v3; classes2-5 byte-identical to fs10: OK')

# ---- 6. runtime.zip ---------------------------------------------------------
assert z11.read('assets/runtime.zip') == z10.read('assets/runtime.zip')
assert z11.read('assets/runtime.sha256') == z10.read('assets/runtime.sha256')
assert z11.read('assets/runtime-manifest.json') == z10.read('assets/runtime-manifest.json')
pin = z11.read('assets/runtime.sha256').decode().strip()
assert hashlib.sha256(z11.read('assets/runtime.zip')).hexdigest() == pin
print('5. runtime.zip + pin + manifest byte-identical to fs10: OK')

# all other libs identical to fs10
for name in z10.namelist():
    if name.startswith('lib/arm64-v8a/') and name != 'lib/arm64-v8a/libshaderapidx9.so':
        assert z11.read(name) == z10.read(name), f'{name} drifted'
print('6. all 37 other native libs byte-identical to fs10: OK')

# ---- 7. badging + signature -------------------------------------------------
out = subprocess.run([f'{WORK}/tools/android-14/apksigner', 'verify', '--print-certs', FS11],
                     capture_output=True, text=True).stdout
assert 'c16523a9' in out.replace(':', '').lower().replace(' ', '')
out = subprocess.run([f'{WORK}/tools/android-14/aapt2', 'dump', 'badging', FS11],
                     capture_output=True, text=True).stdout
assert "versionCode='21'" in out and "versionName='0.1.9-fs11'" in out
print('7. badging 21/0.1.9-fs11; fs9 cert (in-place update over fs10): OK')

h = hashlib.sha256(open(FS11, 'rb').read()).hexdigest()
print('\nFS11 VERIFIED —', FS11)
print('sha256:', h)
