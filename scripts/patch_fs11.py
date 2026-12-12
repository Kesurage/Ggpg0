#!/usr/bin/env python3
"""fs11 patch — enable Source's float-HDR pipeline on the GL port.

Base: fs10-tree (fresh decode of SIGNED fs10). One file touched:
lib/arm64-v8a/libshaderapidx9.so — 3 instruction words.

WHY: fs10 fixed the fs9 glitch by retiring integer-HDR, leaving the 8-bit LDR
lightmap path (hdrType=0/RGBA8888). The user confirms it's stable but flat:
"ambient and bright issues" = no HDR pipeline at all (no exposure adaptation,
no >1.0 light values, 256-level lightmaps). Portal 2's lighting is authored
for HDR. The engine has a THIRD mode — float HDR — which Valve shipped on
OpenGL/CSGO and which is the only mode that is BOTH structurally correct on
ToGL and higher-quality than LDR:

  * HDR_TYPE_FLOAT pages are IMAGE_FORMAT_RGBA16161616F. The lightmap writer
    sets PIXELWRITER_USING_16BIT_FLOAT_FORMAT for 16F (pixelwriter.h), so it
    packs true fp16 bits — valid data, unlike the INTEGER mode (fs9's
    float-bits-as-int16 corruption).
  * ToGL maps D3DFMT_A16B16G16R16F to GL_RGBA16F natively (no conversion);
    Mali-G57 supports RGBA16F textures, filtering, blending, AND RGBA16F
    render targets (GL_EXT_color_buffer_half_float + color_buffer_float in
    the user's captured GL_EXTENSIONS).
  * Render targets (_rt_FullFrameFB etc.) also become RGBA16F — exposure
    control, tonemapping and bloom get real headroom. That's the missing
    "bright" behavior.

WHAT BLOCKS IT (compiled ComputeCapsFromD3D in libshaderapidx9, 0x65d18+):

    bSupportsFloatHDR = m_SupportsShaderModel_3_0 &&  <- SLAMMED false on GL
                        float16Textures && float16RTs (both OK here)
    if (bSupportsFloatHDR && mat_hdr_level == 3)  <- port default is 2
        m_HDRType = FLOAT;      // only ever at level 3
    else if (bSupportsIntegerHDR) m_HDRType = INTEGER;  // broken on ToGL
    else m_HDRType = NONE;      // where we live today (fs10)

THE PATCH (words verified against fs10 bytes with keystone round-trip):

  P1  0x65d20  tbz w8,#8,#0x65d5c  ->  nop
      (drop the SM3.0 slam term from bSupportsFloatHDR; the SM3.0 caps bit
      itself stays false everywhere else — dxlevel stays 90, shader
      families stay *_ps20b, exactly what the shipped shader cache contains)

  P2a 0x65d44  cmp w10,#3          ->  cmp w10,#2
  P2b 0x65d48  csinc w10,w9,wzr,ne ->  csinc w10,wzr,wzr,ne
      Together: mat_hdr_level==2 (the port default and what every P2 map
      execs at load) selects m_HDRType=FLOAT; any other value falls to
      HDR_TYPE_NONE — the proven-safe LDR path. The unsafe INTEGER branch
      becomes unreachable. level==3 power users land NONE too (safer than
      fs9's INTEGER; they can set 2). Without P2b, a level of 0/1 would
      have taken the NE branch into w9=1 INTEGER — the fs9 bug again.

RESULT on the user's device: m_MaxHDRType=FLOAT, m_HDRType=FLOAT at map
load; lightmap pages RGBA16161616F; _rt_* float RTs; M4LM line should read
`hdrType=2 imageFormat=24`. The fs9 log already proved the HDR plumbing
around this (HDRSWITCH, exposure, tonemapping) engages fine on this device.

Everything else: UNTOUCHED (libtogl keeps fs10's caps=norm16 and fs9's
halfFloat upload guard; cfg v3 unchanged; classes2-5 pinned to fs10 bytes;
versionCode 21 / 0.1.9-fs11; fs9 key — in-place update).
"""
import re
import struct
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs11-tree'
VERSION_CODE = 21
VERSION_NAME = '0.1.9-fs11'

# keystone-verified encodings
W_NOP = 0xD503201F           # nop
W_CMP2 = 0x7100095F          # cmp w10, #2
W_CSINC_ZR = 0x1A9F17EA      # csinc w10, wzr, wzr, ne
ORIG_P1 = 0x364001E8         # tbz  w8, #8, #0x65d5c
ORIG_P2A = 0x71000D5F        # cmp  w10, #3
ORIG_P2B = 0x1A9F152A        # csinc w10, w9, wzr, ne

# anchors around the patch site (words extracted from the fs10 binary)
ANCHORS = {
    0x65d18: 0xAA1602EA,   # orr  x10, x23, x22
    0x65d1c: 0xB500020A,   # cbnz x10, 0x65d5c
    0x65d24: 0x910BB26A,   # add  x10, x19, #0x2ec
    0x65d28: 0xB902EE7F,   # str  wzr, [x19, #0x2ec]
    0x65d2c: 0x36A801C8,   # tbz  w8, #0x15, 0x65d64
    0x65d34: 0x5280004C,   # mov  w12, #2
    0x65d3c: 0xB900014C,   # str  w12, [x10]
    0x65d40: 0xB940596A,   # ldr  w10, [x11, #0x58]
    0x65d4c: 0x52800029,   # mov  w9, #1
    0x65d50: 0x1A891529,   # cinc w9, w9, eq   (csinc w9,w9,wzr,eq)
    0x65d54: 0x3700012A,   # tbnz w10, #0, 0x65d78
    0x65d5c: 0x910BB26A,   # add  x10, x19, #0x2ec
    0x65d60: 0xB902EE7F,   # str  wzr, [x19, #0x2ec]
    0x65d78: 0xB85BC3AA,   # ldur w10, [x29, #-0x44]
    0x65d7c: 0xB9027A69,   # str  w9, [x19, #0x278]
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


# ------------------------------------------------ the three words
LIB = f'{TREE}/lib/arm64-v8a/libshaderapidx9.so'
data = bytearray(open(LIB, 'rb').read())
e = Elf(data)

for va, want in ANCHORS.items():
    got = e.word(va)
    if got != want:
        fail(f'anchor {hex(va)}: got {got:08x} want {want:08x}')

for va, orig in [(0x65d20, ORIG_P1), (0x65d44, ORIG_P2A), (0x65d48, ORIG_P2B)]:
    got = e.word(va)
    if got != orig:
        fail(f'patch site {hex(va)}: got {got:08x} want {orig:08x}')
print('all 16 byte-anchors + 3 patch sites OK (fs10 libshaderapidx9)')

e.write_word(0x65d20, W_NOP)
e.write_word(0x65d44, W_CMP2)
e.write_word(0x65d48, W_CSINC_ZR)
open(LIB, 'wb').write(bytes(data))
print('libshaderapidx9.so: SM3 term nop, level gate 3->2, int fallback sealed')

# diff vs fs10 must be exactly 3 words in this lib
z10 = zipfile.ZipFile(f'{WORK}/Portal_2_Android_v0.1.9_fs10.apk')
old = z10.read('lib/arm64-v8a/libshaderapidx9.so')
new = bytes(data)
assert len(old) == len(new)
offs = [i for i, (a, b) in enumerate(zip(old, new)) if a != b]
words = {o & ~3 for o in offs}
assert len(words) == 3, [hex(x) for x in words]
o1 = Elf(old).va_to_offset(0x65d20)
o2 = Elf(old).va_to_offset(0x65d44)
o3 = Elf(old).va_to_offset(0x65d48)
assert {o1, o2, o3} == words, [hex(x) for x in words]
print(f'diff vs fs10: {len(offs)} bytes in exactly the 3 patched words: OK')

# ------------------------------------------------ versions + echo
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
patch(ra, 'echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs10 code=20',
      f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}',
      'RuntimeAssets flavor echo -> fs11')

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

# cfg sanity: fs10 v3 semantics must be untouched
s = open(ra).read()
assert 'mat_bloom_scalefactor_scalar 0.6' in s
assert 'mat_reducefillrate 1' in s
assert 'r_shadowrendertotexture 0' in s
assert 'mat_hdr_level' not in s and 'mat_dynamic_tonemapping' not in s
print('cfg v3 semantics unchanged from fs10: OK')

# ------------------------------------------------ dex preservation
z11base = zipfile.ZipFile(f'{WORK}/Portal_2_Android_v0.1.9_fs10.apk')
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    open(f'{TREE}/{dex}', 'wb').write(z11base.read(dex))
print('classes2-5.dex pinned to fs10 bytes')

print('\nFS11 PATCH COMPLETE')
