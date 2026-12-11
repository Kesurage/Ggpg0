#!/usr/bin/env python3
"""fs9 patch — the REAL lighting fix, v2 of the fs8 attempt.

Two engine-binary edits in lib/arm64-v8a/libtogl.so (both single instructions,
both against the FS8-shipped bytes), plus cfg v3.

WHY fs8 FAILED (verified by disassembling the shipped binary):

Bug 1 — wrong struct offset in the fs8 patch.
  GLMRendererInfoFields extension flags (probe-store chain at 0x73ea0..0x73f44,
  strings decoded from the adrp+add pairs; engine's own M4CAPS log line
  "M4CAPS: norm16=%d colorBufferHalfFloat=%d" reads the same fields):
      +0x5fd  GL_EXT_texture_compression_s3tc
      +0x5fe  GL_EXT_texture_compression_s3tc_srgb   <- fs8 read THIS
      +0x5ff  GL_EXT_color_buffer_half_float          <- should have read THIS
      +0x600  GL_EXT_texture_norm16
  The user's device (Mali-G57, GL_EXTENSIONS captured in engine.log) has
  color_buffer_half_float but NOT s3tc_srgb and NOT norm16 — so fs8's patched
  RGBA16->RGBA16F upload branch never executed. fs8 was a no-op.

Bug 2 — fs7 cfg pinned LDR, downgrading lightmap pages to 8-bit.
  libengine.so ships ConVar mat_hdr_level with default "2" (verified from the
  ConVar constructor: default-string va 0x3aa9e = '2'). Level >= 2 lets the
  engine run HDR: GetHDRType() on GL force-enables and returns m_Caps.m_HDRType;
  with float-HDR support (CheckDeviceFormat(A16B16G16R16F) = S_OK on Mali per
  the legalUsage table) lightmap pages allocate as IMAGE_FORMAT_RGBA16161616F —
  clean 16-bit float lightmaps, no banding (this is what fs1 did by NOT setting
  the cvar, and fs1 was the user-confirmed-good build).
  fs7's 'mat_hdr_level 0' disabled HDR -> HDR_TYPE_NONE -> cmatlightmaps
  allocates IMAGE_FORMAT_RGBA8888 (8-bit) pages -> banding/tint/bleed, exactly
  the reported symptoms. 'mat_dynamic_tonemapping 0' was part of the same wrong
  "pin LDR" theory and goes with it.

fs9 CHANGES:

A) libtogl 0x91618 (convert_texture, fs8-patched guard):
     ldrb w13, [x8, #0x5fe]  ->  ldrb w13, [x8, #0x5ff]
   Now the RGBA16->RGBA16F half-float upload (PR#461) actually engages on
   GPUs with EXT_color_buffer_half_float (Mali-G57 included).

B) libtogl 0x50060 (IDirect3D9::GetDeviceCaps -> FillD3DCaps9 tail):
     ldrb w8, [x9, #0x600]   ->  ldrb w8, [x9, #0x5ff]
   pCaps->SupportInt16Format = EXT_color_buffer_half_float (PR#461 hunk 2:
   'norm16 || color_buffer_half_float'; single-instruction approximation that
   is identical on every GLES3.2-class GPU — they all expose half_float;
   a hypothetical norm16-without-half_float GPU only loses integer-HDR caps
   and falls back to float-HDR/LDR gracefully, the same fallback fs1 used).

C) cfg v3 (RuntimeAssets smali string AND runtime.zip cfg/android_first_run.cfg,
   same semantics on both surfaces):
   REMOVE: mat_hdr_level 0            (bug 2 — let default 2 stand: 16F lightmaps)
           mat_dynamic_tonemapping 0   (same wrong theory)
   KEEP:   mat_bloom_scalefactor_scalar 0.6  (P2ASW bloom tuning)
           mat_reducefillrate 1, r_shadowrendertotexture 0, threading, async,
           shader cache, cl_showfps 2, mat_picmip 0, mat_mipmaptextures 1.
   Result block (18 lines):
     mat_queue_mode 0 / mat_vsync 1 / mat_antialias 0 / mat_autosave_glshaders 1 /
     mat_autoload_glshaders 1 / snd_mix_async 1 / mod_load_mesh_async 1 /
     mod_load_vcollide_async 1 / mod_load_anims_async 1 /
     r_threaded_client_shadow_manager 1 / r_threaded_particles 1 /
     r_threaded_renderables 1 / mat_picmip 0 / mat_mipmaptextures 1 /
     cl_showfps 2 / mat_bloom_scalefactor_scalar 0.6 / mat_reducefillrate 1 /
     r_shadowrendertotexture 0

D) flavor echo -> fs9 code=19; manifest attrs 19 / 0.1.9-fs9.

versionCode 19, versionName 0.1.9-fs9. Signing: NEW key (fs5 key lost in the
sandbox recycle) -> one-time uninstall; saves live under /sdcard/srceng and
survive. The new keystore ships as a release asset so it cannot be lost again.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf, ldrb_w

WORK = '/home/z/work'
TREE = f'{WORK}/fs9-tree'
VERSION_CODE = 19
VERSION_NAME = '0.1.9-fs9'

FS8_BLOCK = ('mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
             'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\n'
             'snd_mix_async 1\\nmod_load_mesh_async 1\\nmod_load_vcollide_async 1\\n'
             'mod_load_anims_async 1\\n'
             'r_threaded_client_shadow_manager 1\\nr_threaded_particles 1\\n'
             'r_threaded_renderables 1\\n'
             'mat_picmip 0\\nmat_mipmaptextures 1\\ncl_showfps 2\\n'
             'mat_hdr_level 0\\n'
             'mat_dynamic_tonemapping 0\\n'
             'mat_bloom_scalefactor_scalar 0.6\\n'
             'mat_reducefillrate 1\\n'
             'r_shadowrendertotexture 0\\n')

FS9_BLOCK = ('mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
             'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\n'
             'snd_mix_async 1\\nmod_load_mesh_async 1\\nmod_load_vcollide_async 1\\n'
             'mod_load_anims_async 1\\n'
             'r_threaded_client_shadow_manager 1\\nr_threaded_particles 1\\n'
             'r_threaded_renderables 1\\n'
             'mat_picmip 0\\nmat_mipmaptextures 1\\ncl_showfps 2\\n'
             'mat_bloom_scalefactor_scalar 0.6\\n'
             'mat_reducefillrate 1\\n'
             'r_shadowrendertotexture 0\\n')


def fail(m):
    print('PATCH FAILED:', m)
    sys.exit(1)


def patch(path, old, new, label, count=1):
    s = open(path, encoding='utf-8').read()
    if s.count(old) != count:
        fail(f'{label}: expected {count} anchor(s), found {s.count(old)}')
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print('patched:', label)


# ------------------------------------------------ A+B: libtogl.so binary
TOGL = f'{TREE}/lib/arm64-v8a/libtogl.so'
data = bytearray(open(TOGL, 'rb').read())
e = Elf(data)  # pass the bytearray so write_word mutates it

# anchor checks against the FS8 bytes
for va, want, label in [
    (0x91610, 0x5400032b, 'fs8 guard b.lt 0x91674'),
    (0x91614, 0xF9400108, 'fs8 ldr x8,[x8]'),
    (0x91618, 0x3957F90D, 'fs8 ldrb w13,[x8,#0x5fe]  (WRONG FIELD)'),
    (0x9161c, 0x3400026D, 'fs8 cbz w13,0x91668'),
    (0x5005c, 0x2912A26A, 'caps stp w10,w8,[x19,#0x94]'),
    (0x50060, 0x39580128, 'caps ldrb w8,[x9,#0x600]'),
    (0x50064, 0xB9009E68, 'caps str w8,[x19,#0x9c]'),
]:
    got = e.word(va)
    if got != want:
        fail(f'anchor {label}: got {got:08x} want {want:08x}')
print('all 7 byte-anchors OK (fs8 libtogl)')

# A) guard offset fix
e.write_word(0x91618, ldrb_w(13, 8, 0x5ff))
# B) caps field fix
e.write_word(0x50060, ldrb_w(8, 9, 0x5ff))

# verify round-trip
assert e.word(0x91618) == ldrb_w(13, 8, 0x5ff) == 0x3957FD0D, hex(e.word(0x91618))
assert e.word(0x50060) == ldrb_w(8, 9, 0x5ff) == 0x3957FD28, hex(e.word(0x50060))
open(TOGL, 'wb').write(bytes(data))
print('libtogl.so: 2 instructions patched (0x5fe->0x5ff upload guard, 0x600->0x5ff caps)')

# diff count vs fs8 libtogl: imm12 0x5fe->0x5ff crosses a byte boundary in the
# guard word (2 bytes changed) and not in the caps word (1 byte) -> 3 bytes total
fs8_togl = zipfile.ZipFile(f'{WORK}/fs8.apk').read('lib/arm64-v8a/libtogl.so')
new_togl = bytes(data)
diffs = [i for i, (a, b) in enumerate(zip(fs8_togl, new_togl)) if a != b]
print(f'libtogl diff vs fs8: {len(diffs)} bytes at file offsets {[hex(x) for x in diffs]}')
assert len(diffs) == 3
# all diffs must sit inside the two patched instruction words
o_guard = Elf(fs8_togl).va_to_offset(0x91618)
o_caps = Elf(fs8_togl).va_to_offset(0x50060)
for i in diffs:
    assert o_guard <= i < o_guard + 4 or o_caps <= i < o_caps + 4

# ------------------------------------------------ C: smali cfg block
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
patch(ra, f'const-string p1, "{FS8_BLOCK}"',
      f'const-string p1, "{FS9_BLOCK}"', 'RuntimeAssets cfg fs8 -> fs9 (drop hdr_level/tonemapping)')

# ------------------------------------------------ D: echo + versions
patch(ra, 'echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs8 code=18',
      f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}',
      'RuntimeAssets flavor echo -> fs9')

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

# ---------------------------------------- C: runtime.zip cfg entry
base_zip = zipfile.ZipFile(f'{TREE}/assets/runtime.zip')
cfg_arc = 'cfg/android_first_run.cfg'
base_cfg = base_zip.read(cfg_arc).decode('utf-8')

FS8_LINES = ('mat_queue_mode 0\nmat_vsync 1\nmat_antialias 0\n'
             'mat_autosave_glshaders 1\nmat_autoload_glshaders 1\n'
             'snd_mix_async 1\nmod_load_mesh_async 1\nmod_load_vcollide_async 1\n'
             'mod_load_anims_async 1\n'
             'r_threaded_client_shadow_manager 1\nr_threaded_particles 1\n'
             'r_threaded_renderables 1\n'
             'mat_picmip 0\nmat_mipmaptextures 1\ncl_showfps 2\n'
             'mat_hdr_level 0\n'
             'mat_dynamic_tonemapping 0\n'
             'mat_bloom_scalefactor_scalar 0.6\n'
             'mat_reducefillrate 1\n'
             'r_shadowrendertotexture 0\n')
FS9_LINES = ('mat_queue_mode 0\nmat_vsync 1\nmat_antialias 0\n'
             'mat_autosave_glshaders 1\nmat_autoload_glshaders 1\n'
             'snd_mix_async 1\nmod_load_mesh_async 1\nmod_load_vcollide_async 1\n'
             'mod_load_anims_async 1\n'
             'r_threaded_client_shadow_manager 1\nr_threaded_particles 1\n'
             'r_threaded_renderables 1\n'
             'mat_picmip 0\nmat_mipmaptextures 1\ncl_showfps 2\n'
             'mat_bloom_scalefactor_scalar 0.6\n'
             'mat_reducefillrate 1\n'
             'r_shadowrendertotexture 0\n')

if FS8_LINES in base_cfg:
    new_cfg = base_cfg.replace(FS8_LINES, FS9_LINES)
    print('zip-cfg fs8 block -> fs9')
elif FS9_LINES in base_cfg:
    new_cfg = base_cfg
    print('zip-cfg already fs9 (idempotent)')
else:
    fail('fs8 zip-cfg block not found')
cfg_bytes = new_cfg.encode('utf-8')

out_zip = f'{WORK}/runtime-fs9.zip'
if os.path.exists(out_zip):
    os.remove(out_zip)
with zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
    for info in base_zip.infolist():
        d = cfg_bytes if info.filename == cfg_arc else base_zip.read(info.filename)
        zout.writestr(info, d)
print(f'runtime-fs9.zip: {len(base_zip.infolist())} entries')

digest = hashlib.sha256(open(out_zip, 'rb').read()).hexdigest()
open(f'{TREE}/assets/runtime.sha256', 'w').write(digest + '\n')
shutil.copy2(out_zip, f'{TREE}/assets/runtime.zip')
print('runtime.sha256 ->', digest)

manifest = json.loads(open(f'{TREE}/assets/runtime-manifest.json').read())
manifest[cfg_arc] = hashlib.sha256(cfg_bytes).hexdigest()
open(f'{TREE}/assets/runtime-manifest.json', 'w').write(
    json.dumps(manifest, indent=2, sort_keys=True) + '\n')
print('manifest cfg hash ->', manifest[cfg_arc][:16])

# sanity
with zipfile.ZipFile(out_zip) as z:
    assert z.testzip() is None
    lines = [l.strip() for l in z.read(cfg_arc).decode().splitlines()]
    for want in ['mat_queue_mode 0', 'mat_autosave_glshaders 1',
                 'r_threaded_particles 1', 'cl_showfps 2',
                 'mat_bloom_scalefactor_scalar 0.6',
                 'mat_reducefillrate 1', 'r_shadowrendertotexture 0']:
        assert want in lines, f'missing {want}'
    assert not any(('hdr_level' in l or 'tonemapping' in l or
                    'filterlightmaps' in l or 'trilinear' in l or
                    'forceaniso' in l) for l in lines), 'stale cvar present'
    assert hashlib.sha256(z.read(cfg_arc)).hexdigest() == manifest[cfg_arc]
    assert len(z.namelist()) == len(base_zip.namelist())
print('zip integrity + cfg v3 + manifest consistency: OK')

# smali matches zip semantics
sm = open(ra).read()
assert 'mat_bloom_scalefactor_scalar 0.6' in sm
assert 'mat_hdr_level' not in sm and 'mat_dynamic_tonemapping' not in sm
assert f'version={VERSION_NAME} code={VERSION_CODE}' in sm
print('smali/zip semantics agreement: OK')

# ------------------------------------------------ dex preservation
z8 = zipfile.ZipFile(f'{WORK}/fs8.apk')
z1 = zipfile.ZipFile(f'{WORK}/fs1.apk')
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    h8 = z8.read(dex)
    h1 = z1.read(dex)
    assert h8 == h1, f'{dex} drifted in fs8!?'
    open(f'{TREE}/{dex}', 'wb').write(h1)
print('classes2-5.dex pinned to fs1 bytes at tree top level')

print('\nFS9 PATCH SET COMPLETE')
