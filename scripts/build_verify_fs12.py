#!/usr/bin/env python3
"""fs12 build + verify: patched fs12-tree -> sign (fs9 key) -> full battery."""
import hashlib
import os
import struct
import subprocess
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_LITTLE_ENDIAN

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs12-tree'
TOOLS = f'{WORK}/tools'
KEYSTORE = '/home/z/my-project/download/ggpg0-release/ggpg0-fs9.keystore'
UNSIGNED = f'{WORK}/fs12-unsigned.apk'
ALIGNED = f'{WORK}/fs12-aligned.apk'
SIGNED = f'{WORK}/Portal_2_Android_v0.1.9_fs12.apk'
FS11 = f'{WORK}/Portal_2_Android_v0.1.9_fs11.apk'


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        print('FAILED:', ' '.join(cmd[:3]))
        sys.exit(1)
    return r.stdout


run(['java', '-jar', f'{TOOLS}/apktool.jar', 'b', TREE, '-o', UNSIGNED])
print('built', UNSIGNED)
run([f'{TOOLS}/android-14/zipalign', '-f', '-p', '4', UNSIGNED, ALIGNED])
print('zipaligned', ALIGNED)
run([f'{TOOLS}/android-14/apksigner', 'sign',
     '--ks', KEYSTORE, '--ks-key-alias', 'ggpg0',
     '--ks-pass', 'pass:ggpg0-portal2-fs9', '--key-pass', 'pass:ggpg0-portal2-fs9',
     '--v1-signing-enabled', 'true', '--v2-signing-enabled', 'true',
     '--v3-signing-enabled', 'false', '--out', SIGNED, ALIGNED])
print('signed', SIGNED)

# ------------------------------------------------------------------ verify
z = zipfile.ZipFile(SIGNED)
z11 = zipfile.ZipFile(FS11)
lib = z.read('lib/arm64-v8a/libclient.so')
e = Elf(bytearray(lib))
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

assert e.word(0x449e60) == 0x52800000, hex(e.word(0x449e60))
assert e.word(0x449e64) == 0xD65F03C0
o = e.va_to_offset(0x449e60)
for i in md.disasm(lib[o:o + 8], 0x449e60):
    print(f'  {i.address:#x}: {i.mnemonic} {i.op_str}')
print('1. predicate patched to "mov w0,#0; ret": OK')

old = z11.read('lib/arm64-v8a/libclient.so')
offs = [i for i, (a, b) in enumerate(zip(old, lib)) if a != b]
assert {x & ~3 for x in offs} == {e.va_to_offset(0x449e60)}
print(f'2. diff vs fs11 = {len(offs)} bytes in that one word: OK')

# emulate the caller gate: should_meter_run -> w0=0 -> tbz skips the meter call
BASE = 0x10000
code = bytes(lib[e.va_to_offset(0x449e60):e.va_to_offset(0x449e60) + 8])
mu = Uc(UC_ARCH_ARM64, UC_MODE_LITTLE_ENDIAN)
STACK = 0x40000
mu.mem_map(BASE, 0x1000)
mu.mem_map(STACK, 0x1000)
mu.mem_write(BASE, code)
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_X0
mu.reg_write(UC_ARM64_REG_LR, BASE + 0x100)   # ret lands on a mapped nop pad
mu.reg_write(UC_ARM64_REG_SP, STACK + 0x800)
mu.mem_write(BASE + 0x100, b'\x1f\x20\x03\xd5')  # nop (safe halt target)
mu.emu_start(BASE, BASE + 4)                  # run the movz, stop before ret
assert mu.reg_read(UC_ARM64_REG_X0) == 0, mu.reg_read(UC_ARM64_REG_X0)
# and with the ORIGINAL word it must return 1
mu2 = Uc(UC_ARCH_ARM64, UC_MODE_LITTLE_ENDIAN)
mu2.mem_map(BASE, 0x1000)
mu2.mem_write(BASE, (0x52800020).to_bytes(4, 'little'))
mu2.emu_start(BASE, BASE + 4)
assert mu2.reg_read(UC_ARM64_REG_X0) == 1, mu2.reg_read(UC_ARM64_REG_X0)
print('3. Unicorn: patched word loads w0=0 (fs11 word loads w0=1); '
      'caller tbz then always skips the meter: OK')

for name in z11.namelist():
    if name.startswith('lib/arm64-v8a/') and name != 'lib/arm64-v8a/libclient.so':
        assert z.read(name) == z11.read(name), f'{name} drifted vs fs11'
print('4. all 37 other native libs byte-identical to fs11 '
     '(fs11 float-HDR shaderapi + fs10 togl intact): OK')

dex = z.read('classes.dex')
assert b'version=0.1.9-fs12 code=22' in dex
assert b'mat_hdr_level' not in dex and b'mat_dynamic_tonemapping' not in dex
for d in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    assert z.read(d) == z11.read(d), f'{d} drifted'
print('5. classes.dex fs12 echo; classes2-5 = fs11 bytes: OK')

assert z.read('assets/runtime.zip') == z11.read('assets/runtime.zip')
assert z.read('assets/runtime.sha256') == z11.read('assets/runtime.sha256')
print('6. runtime.zip + pin byte-identical to fs11: OK')

out = run([f'{TOOLS}/android-14/apksigner', 'verify', '--print-certs', SIGNED])
assert 'c16523a9' in out.replace(':', '').lower().replace(' ', '')
out = run([f'{TOOLS}/android-14/aapt2', 'dump', 'badging', SIGNED])
assert "versionCode='22'" in out and "versionName='0.1.9-fs12'" in out
print('7. badging 22/0.1.9-fs12; fs9 cert (in-place update over fs11): OK')

print('\nFS12 VERIFIED —', SIGNED)
print('size:', os.path.getsize(SIGNED))
print('sha256:', hashlib.sha256(open(SIGNED, 'rb').read()).hexdigest())
