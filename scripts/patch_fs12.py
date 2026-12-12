#!/usr/bin/env python3
"""fs12 patch — stop the fork's per-frame exposure meter (the fs11 regression).

Base: fresh apktool decode of SIGNED fs11. ONE word in libclient.so.

THE DIAGNOSIS (all from disassembly of the fork's own binaries):

fs11 enabled float HDR. The visuals improved (the user confirmed) because
lightmap pages became native RGBA16F and the HDR pipeline engaged. But the
fork ships a CUSTOM exposure meter (upstream has nothing like it):

  * `CViewRender`-override (0x45e710) calls, every frame at 0x46038c:
        `bl 0x449e60`  -- "should the meter run?" -- which is literally
                          `mov w0,#1 ; ret`  (ALWAYS YES)
        then `bl 0x449e68` -- the 11.7KB meter state machine.
  * the only other gate is `building_cubemaps == 0`, always true in-game.
  * the meter renders to `_rt_Portal2AndroidExposure` (32x32) and reads it
    back via `ShaderAPI_Portal2ExposureReadback` (exported from
    libshaderapidx9 at 0x5e44c): bindFramebuffer(GL_READ_FRAMEBUFFER) ->
    glReadPixels(RGBA/UNSIGNED_BYTE) -> restore state. Synchronous
    glReadPixels on a tiled GPU (Mali-G57) flushes the whole render pipe.
  * in fs9/fs10 this ran against an 8-bit LDR frame and was cheap enough;
    in fs11's float mode the readback comes from an fp16 FBO with format
    conversion -> full stall EVERY frame => the reported ~5x slowdown.
  * the same meter drives the fork's own exposure clamp; its calibration
    (0.18/avg-style targets against a 32x32 sample) is mis-tuned for
    Portal 2's authored float values in dark areas => crushed shadows.

THE PATCH: make "should the meter run" answer NO.

  0x449e60: 0x52800020  `movz w1... w0,#1` -> 0x52800000 `movz w0,#0`

  * the caller's `tbz w0,#0` then always skips the meter call;
  * the meter, its FBO, its readbacks, its exposure clamp never execute --
    byte-for-byte the same as the code path taken when building_cubemaps!=0
    (an engine-supported branch, not a new one);
  * the composite falls back to the static exposure constants in .data
    (0x97526c = 1.0 target, 0x975270 = 1.0 current) = brightness exactly as
    authored -- this is what fixes "shadows too dark";
  * 0x449e60 has exactly ONE caller (verified: BL scan across .text), so
    nothing else is affected;
  * fs11's libshaderapidx9 (float-HDR caps) and libtogl are byte-identical
    in fs12: the visual improvement stays.

Everything else: versionCode 22 / 0.1.9-fs12, cfg unchanged, classes2-5
pinned to fs11 bytes, fs9 key (in-place update).
"""
import re
import struct
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs12-tree'
VERSION_CODE = 22
VERSION_NAME = '0.1.9-fs12'

W_OLD = 0x52800020   # movz w0, #1
W_NEW = 0x52800000   # movz w0, #0
SITE = 0x449e60      # should_meter_run

# anchors: the predicate body and the caller gate (words extracted from fs11)
ANCHORS = {
    0x449e60: 0x52800020,   # movz w0, #1        <- patch site
    0x449e64: 0xD65F03C0,   # ret
    0x449e68: 0x6DB82BEB,   # stp d11,d10,[sp,#-0x80]! (meter entry, untouched)
    0x46038c: 0x97FFA6B5,   # bl 0x449e60
    0x460390: 0x360000C0,   # tbz w0,#0,0x4603a8 (skip meter)
    0x4603a4: 0x97FFA6B1,   # bl 0x449e68 (meter)
}


def fail(m):
    print('PATCH FAILED:', m)
    sys.exit(1)


def patch(path, old, new, label, count=1):
    s = open(path, encoding='utf-8').read()
    if s.count(old) != count:
        fail(f'{label}: expected {count} anchor(s), found {s.count(old)}')
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print('patched:', label)


# ------------------------------------------------ the one word
LIB = f'{TREE}/lib/arm64-v8a/libclient.so'
data = bytearray(open(LIB, 'rb').read())
e = Elf(data)

for va, want in ANCHORS.items():
    got = e.word(va)
    if got != want:
        fail(f'anchor {hex(va)}: got {got:08x} want {want:08x}')
print('all 6 byte-anchors OK (predicate + caller gate, fs11 libclient)')

if e.word(SITE) != W_OLD:
    fail(f'patch site: got {e.word(SITE):08x} want {W_OLD:08x}')
e.write_word(SITE, W_NEW)
open(LIB, 'wb').write(bytes(data))
print(f'libclient.so: should_meter_run 0x{SITE:x} -> movz w0,#0 (meter never runs)')

# diff vs fs11 must be exactly the bytes of 1 word (movz 1->0 flips 2 bytes,
# but the literal pool keeps whole-word identity so allow 2..4 bytes in one word)
z11 = zipfile.ZipFile(f'{WORK}/Portal_2_Android_v0.1.9_fs11.apk')
old = z11.read('lib/arm64-v8a/libclient.so')
new = bytes(data)
assert len(old) == len(new)
offs = [i for i, (a, b) in enumerate(zip(old, new)) if a != b]
assert len(offs) <= 4, offs
assert {o & ~3 for o in offs} == {e.va_to_offset(SITE)}, offs
print(f'diff vs fs11: {len(offs)} bytes, all inside the 1 patched word: OK')

# ------------------------------------------------ versions + echo
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
patch(ra, 'echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs11 code=21',
      f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}',
      'RuntimeAssets flavor echo -> fs12')

yml = open(f'{TREE}/apktool.yml').read()
yml = re.sub(r'versionCode: \d+', f'versionCode: {VERSION_CODE}', yml)
yml = re.sub(r"versionName: '?[^'\n]*'?", f"versionName: '{VERSION_NAME}'", yml)
open(f'{TREE}/apktool.yml', 'w').write(yml)
print(f'apktool.yml versionInfo -> {VERSION_CODE}/{VERSION_NAME}')

mp = f'{TREE}/AndroidManifest.xml'
ms = open(mp, encoding='utf-8').read()
ms = re.sub(r'android:versionCode="\d+"', f'android:versionCode="{VERSION_CODE}"', ms)
ms = re.sub(r'android:versionName="[^"]*"', f'android:versionName="{VERSION_NAME}"', ms)
open(mp, 'w', encoding='utf-8').write(ms)
print(f'manifest attrs -> {VERSION_CODE}/{VERSION_NAME}')

s = open(ra).read()
assert 'mat_bloom_scalefactor_scalar 0.6' in s
assert 'mat_hdr_level' not in s and 'mat_dynamic_tonemapping' not in s
print('cfg semantics unchanged from fs11: OK')

# ------------------------------------------------ dex preservation
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    open(f'{TREE}/{dex}', 'wb').write(z11.read(dex))
print('classes2-5.dex pinned to fs11 bytes')

print('\nFS12 PATCH COMPLETE')
