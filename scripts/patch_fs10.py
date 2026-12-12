#!/usr/bin/env python3
"""fs10 patch — revert the fs9 caps change that put lightmaps on the broken
integer-HDR path. One instruction. Base: fs9-tree (fresh decode of signed fs9).

WHAT fs9'S LOG REVEALED (upload/logs/1-engine.log, banner 0.5.1+9b82ea96 — our build):

    M4LM: lightmap page 0 512x256 hdrType=1 imageFormat=25

hdrType=1 = HDR_TYPE_INTEGER; imageFormat=25 = IMAGE_FORMAT_RGBA16161616.
fs9's caps patch (ldrb @0x50060 reading +0x5ff) made SupportInt16Format=1 on
Mali, so the engine selected integer-HDR lightmaps for the first time ever on
this port. That path is structurally broken on the ToGL GL translation layer:

  * cmatlightmaps' HDRI writer writes texels with CPixelWriter::WritePixelNoAdvanceF;
  * for IMAGE_FORMAT_RGBA16161616 the pixel writer does NOT set
    PIXELWRITER_USING_FLOAT_FORMAT (only 16F/32F formats do), so the fp32
    branch packs the raw IEEE-754 BITS of the 0..1 float into the u16 slots
    (its Assert(IsUsingFloatFormat()) is compiled out — the shipped cmdline
    has -hushasserts);
  * a 0.5 lightmap texel is float bits 0x3F000000 -> slot gets 0x0000: almost
    every texel lands as 0x0000 with occasional low-mantissa bits, regardless
    of what the upload side does with them (the PR#461 u16->f16 conversion
    assumes linear ints, and the pre-fs8 >>8 path assumed the same);
  * net effect: near-black lightmaps with sparkles = the reported
    "lighting issues glitching".

The stock app (and our fs1, the user-confirmed-good look) run hdrType=0 /
IMAGE_FORMAT_RGBA8888 lightmap pages: the LDR writer packs proper 0..255 ints,
and the GL upload is a plain RGBA8. Nothing in that path touches 16-bit
formats at all.

fs10 CHANGES (one instruction, in lib/arm64-v8a/libtogl.so):

  0x50060: ldrb w8, [x9, #0x5ff]  ->  ldrb w8, [x9, #0x600]
           (SupportInt16Format = EXT_texture_norm16 again — the stock field)

With SupportInt16Format=0 on Mali (no norm16), bSupportsIntegerHDR=0 and
m_MaxHDRType stays HDR_TYPE_NONE: lightmap pages return to RGBA8888, matching
fs1/stock. Float-HDR (also correct on this GPU) was considered and rejected:
enabling it requires un-slamming m_SupportsShaderModel_3_0 in
shaderdevicedx8, which risks flipping shader family selection (ps20b -> ps30)
against a shipped .vcs cache that does not contain ps30 families — crash risk
for zero visual gain over the already-validated 8-bit look.

KEPT from fs9:
  * the fs8 upload-guard fix at 0x91618 (ldrb +0x5ff half_float): after the
    caps revert no lightmap page is RGBA16 any more, so the guard is dormant;
    it remains correct for any genuinely-integer-16 VTF upload (e.g. normal
    maps authored as 16-bit), and harmless otherwise.
  * cfg v3 (no mat_hdr_level / mat_dynamic_tonemapping lines, bloom 0.6,
    perf set) — unchanged from fs9.

EXPECTED NEW LOG LINE (the verification target for the user's next session):
    M4LM: lightmap page 0 ... hdrType=0 imageFormat=0

versionCode 20, versionName 0.1.9-fs10. Signed with the fs9 keystore —
updates in place over fs9, no uninstall, saves preserved.
"""
import re
import struct
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf, ldrb_w

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs10-tree'
VERSION_CODE = 20
VERSION_NAME = '0.1.9-fs10'


def fail(m):
    print('PATCH FAILED:', m)
    sys.exit(1)


def patch(path, old, new, label, count=1):
    s = open(path, encoding='utf-8').read()
    if s.count(old) != count:
        fail(f'{label}: expected {count} anchor(s), found {s.count(old)}')
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print('patched:', label)


# ------------------------------------------------ the one-instruction revert
TOGL = f'{TREE}/lib/arm64-v8a/libtogl.so'
data = bytearray(open(TOGL, 'rb').read())
e = Elf(data)

# anchors against the fs9 bytes
for va, want, label in [
    (0x91610, 0x5400032b, 'fs8/fs9 guard b.lt 0x91674'),
    (0x91618, 0x3957FD0D, 'fs9 guard ldrb w13,[x8,#0x5ff]  (KEPT)'),
    (0x5005c, 0x2912A26A, 'caps stp w10,w8,[x19,#0x94]'),
    (0x50060, 0x3957FD28, 'fs9 caps ldrb w8,[x9,#0x5ff]  (WRONG — revert)'),
    (0x50064, 0xB9009E68, 'caps str w8,[x19,#0x9c]'),
]:
    got = e.word(va)
    if got != want:
        fail(f'anchor {label}: got {got:08x} want {want:08x}')
print('all 5 byte-anchors OK (fs9 libtogl)')

# revert: SupportInt16Format reads norm16 (+0x600) again
e.write_word(0x50060, ldrb_w(8, 9, 0x600))
assert e.word(0x50060) == 0x39580128, hex(e.word(0x50060))
# guard stays fixed
assert e.word(0x91618) == 0x3957FD0D
open(TOGL, 'wb').write(bytes(data))
print('libtogl.so: caps read reverted to +0x600 (norm16); fs9 guard kept')

# diff vs fs9 must be confined to the caps word (imm12 0x5ff->0x600: 2 bytes,
# 0x5ff and 0x600 straddle a byte boundary in the encoded imm12 field)
fs9_togl = zipfile.ZipFile(f'{WORK}/fs9.apk').read('lib/arm64-v8a/libtogl.so')
new_togl = bytes(data)
diffs = [i for i, (a, b) in enumerate(zip(fs9_togl, new_togl)) if a != b]
o_caps = Elf(fs9_togl).va_to_offset(0x50060)
print(f'libtogl diff vs fs9: {len(diffs)} bytes at {[hex(x) for x in diffs]}')
assert len(diffs) == 2 and all(o_caps <= i < o_caps + 4 for i in diffs)

# ------------------------------------------------ versions + echo
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
patch(ra, 'echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs9 code=19',
      f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}',
      'RuntimeAssets flavor echo -> fs10')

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

# cfg sanity: fs9 block unchanged (no hdr cvars, bloom + perf present)
s = open(ra).read()
assert 'mat_bloom_scalefactor_scalar 0.6' in s
assert 'mat_reducefillrate 1' in s
assert 'r_shadowrendertotexture 0' in s
assert 'mat_hdr_level' not in s and 'mat_dynamic_tonemapping' not in s
print('cfg v3 semantics unchanged from fs9: OK')

# ------------------------------------------------ dex preservation
z9 = zipfile.ZipFile(f'{WORK}/fs9.apk')
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    h9 = z9.read(dex)
    open(f'{TREE}/{dex}', 'wb').write(h9)
print('classes2-5.dex pinned to fs9 bytes at tree top level')

print('\nFS10 PATCH COMPLETE')
