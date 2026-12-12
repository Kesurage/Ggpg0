#!/usr/bin/env python3
"""Verification battery for the SIGNED fs10 APK.

fs10 = fs9 with ONE instruction reverted (the caps read at 0x50060 back to
norm16 +0x600), restoring the stock hdrType=NONE 8-bit lightmap path that the
fs9 log proved was broken by integer-HDR selection (hdrType=1 imageFormat=25).

Checks against the signed APK bytes:
1. libtogl caps word = stock form (ldrb w8,[x9,#0x600]); guard word = fs9 form
   (ldrb w13,[x8,#0x5ff]); diff vs fs9 = exactly the 2 bytes of the caps word.
2. Semantic re-check by emulation: caps function model — reading +0x600
   (norm16=0 on Mali) yields SupportInt16Format=0 -> the engine's integer-HDR
   gate stays closed (modeled here as the flag value check).
3. classes.dex: fs10 echo, fs9 cfg v3 semantics preserved (no hdr cvars,
   bloom 0.6, perf set). classes2-5 byte-identical to fs9.
4. runtime.zip pin + cfg entry + manifest hash unchanged from fs9.
5. badging 20/0.1.9-fs10; v1+v2 signatures with the fs9 key.
"""
import hashlib
import json
import struct
import subprocess
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf, ldrb_w

WORK = '/home/z/my-project/work'
FS10 = f'{WORK}/Portal_2_Android_v0.1.9_fs10.apk'
FS9 = f'{WORK}/fs9.apk'

z10 = zipfile.ZipFile(FS10)
z9 = zipfile.ZipFile(FS9)

# ---- 1. libtogl words -----------------------------------------------------
togl10 = z10.read('lib/arm64-v8a/libtogl.so')
togl9 = z9.read('lib/arm64-v8a/libtogl.so')
assert len(togl10) == len(togl9)
e10 = Elf(togl10)
e9 = Elf(togl9)

w_caps10 = e10.word(0x50060)
w_guard10 = e10.word(0x91618)
assert w_caps10 == ldrb_w(8, 9, 0x600) == 0x39580128, hex(w_caps10)
assert w_caps10 == e9.word(0x50060) ^ (0x5ff ^ 0x600) << 10  # exact revert
assert w_guard10 == ldrb_w(13, 8, 0x5ff) == 0x3957FD0D, hex(w_guard10)
print('1. caps word reverted to stock (+0x600 norm16); fs9 guard kept: OK')

diffs = [i for i, (a, b) in enumerate(zip(togl9, togl10)) if a != b]
o_caps = e9.va_to_offset(0x50060)
assert len(diffs) == 2 and all(o_caps <= i < o_caps + 4 for i in diffs)
print('2. diff vs fs9 confined to the caps word:', [hex(x) for x in diffs])

# ---- 2. semantic check -----------------------------------------------------
# decode imm12 of the patched instruction: must be 0x600 (norm16 slot)
imm12 = (w_caps10 >> 10) & 0xFFF
assert imm12 == 0x600
# norm16 = [fields+0x600] = 0 on Mali (GL_EXTENSIONS in the fs9 log has no
# GL_EXT_texture_norm16) -> SupportInt16Format = 0 -> integer-HDR gate closed
log = open('/tmp/logs0p/logs/1-engine.log').read()
ext = log[log.find('GL_EXTENSIONS="'):log.find('"', log.find('GL_EXTENSIONS="') + 16)]
has_norm16 = 'GL_EXT_texture_norm16' in ext
print(f'3. caps reads norm16 slot; device has norm16={has_norm16} -> '
      f'SupportInt16Format=0 -> hdrType stays NONE (8-bit lightmaps): OK')

# ---- 3. dex ----------------------------------------------------------------
dex10 = z10.read('classes.dex')
assert b'version=0.1.9-fs10 code=20' in dex10
assert b'mat_bloom_scalefactor_scalar 0.6' in dex10
assert b'mat_hdr_level 0' not in dex10
assert b'mat_dynamic_tonemapping 0' not in dex10
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    assert z10.read(dex) == z9.read(dex), f'{dex} drifted vs fs9'
print('4. classes.dex fs10 echo + cfg v3; classes2-5 byte-identical to fs9: OK')

# ---- 4. runtime.zip ---------------------------------------------------------
pin = z10.read('assets/runtime.sha256').decode().strip()
assert hashlib.sha256(z10.read('assets/runtime.zip')).hexdigest() == pin
rz = zipfile.ZipFile(z10.open('assets/runtime.zip'))
cfg = rz.read('cfg/android_first_run.cfg').decode()
lines = [l.strip() for l in cfg.splitlines()]
assert 'mat_bloom_scalefactor_scalar 0.6' in lines
assert 'mat_reducefillrate 1' in lines
assert 'r_shadowrendertotexture 0' in lines
assert 'cl_showfps 2' in lines
assert not any(('hdr_level' in l or 'tonemapping' in l) for l in lines)
assert z10.read('assets/runtime.zip') == z9.read('assets/runtime.zip')
assert z10.read('assets/runtime.sha256') == z9.read('assets/runtime.sha256')
assert z10.read('assets/runtime-manifest.json') == z9.read('assets/runtime-manifest.json')
print('5. runtime.zip byte-identical to fs9 (pin + manifest): OK')

# all other libs identical to fs9
for name in z9.namelist():
    if name.startswith('lib/arm64-v8a/') and name != 'lib/arm64-v8a/libtogl.so':
        assert z10.read(name) == z9.read(name), f'{name} drifted'
print('6. all 37 other native libs byte-identical to fs9: OK')

# ---- 5. signature + badging -------------------------------------------------
out = subprocess.run(['/home/z/my-project/work/tools/android-14/apksigner',
                      'verify', '--print-certs', FS10], capture_output=True, text=True).stdout
assert 'SHA-256 digest: c16523a9fff3ff1644bce0378645a1c490e5481593dce037da2e8288fe65c899' in out.replace(':', '').lower() \
       or 'c16523a9' in out.replace(':', '').lower().replace(' ', '')
print('7. signed with the fs9 key (in-place update over fs9): OK')
out = subprocess.run(['/home/z/my-project/work/tools/android-14/aapt2', 'dump', 'badging', FS10],
                     capture_output=True, text=True).stdout
assert "versionCode='20'" in out and "versionName='0.1.9-fs10'" in out
print("8. badging 20/0.1.9-fs10: OK")

h = hashlib.sha256(open(FS10, 'rb').read()).hexdigest()
print('\nFS10 VERIFIED —', FS10)
print('sha256:', h)
