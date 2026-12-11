#!/usr/bin/env python3
"""fs7 patch — lighting + performance pass, informed by P2ASW where portable.

Base: fs7-tree (fresh decode of signed fs6.apk). Changes:

1. cfg v2 (RuntimeAssets smali string AND runtime.zip cfg entry, same semantics):
   KEEP from fs6: queue 0, vsync, no-AA, GL shader cache, async audio/model
   loads, r_threaded_* client threading, mat_picmip 0, mat_mipmaptextures 1,
   cl_showfps 2 (user-requested counter).
   REMOVE: mat_filterlightmaps 1  -> the wrong lever on this GLES port:
   linear-filtering the lightmap atlases bleeds texels across pages ->
   "lighting issues" (glowing seams, wrong-tint patches). fs1 (the build
   the user confirmed looked right) never set it.
   ADD (all probed in the shipped ARM64 .so files):
   - mat_bloom_scalefactor_scalar 0.6   <- P2ASW's Portal-bloom fix, the one
     thing from EpicSentry/P2ASW that is portable data: their modsettings.cfg
     tunes bloom down to 0.6 for exactly the "too bright / washed lighting"
     symptom. cvar confirmed in libclient.so.
   - mat_hdr_level 0   (engine is LDR-only GLES port; stops HDR remnant path)
   - mat_dynamic_tonemapping 0  (fs4's autoexposure-off in convar form)
   - mat_reducefillrate 1  (speed: cheaper fill on Mali-G57)
   - r_shadowrendertotexture 0  (big Mali-G57 win; blob-ish but stable
     shadows instead of RTT pass per shadow light)
2. flavor echo -> fs7 code 17; manifest attrs 17/0.1.9-fs7 (apktool takes
   them from the manifest tag, NOT apktool.yml — fs6 lesson).
3. runtime.zip: rebuild with patched cfg entry, re-pin sha, update manifest.

P2ASW merge verdict (release-notes text): EpicSentry/P2ASW is a Windows x86
Alien-Swarm-branch SDK (VS2013, D3D9-only fxc shaders, no Android/ARM64/GLES
code, no published binaries). Its engine/DLL code cannot be linked into our
prebuilt ARM64 GLES engine. What merged: the portable data — their bloom
tuning, plus their confirmation that Portal's lighting look depends on
post-process tuning in the game layer, not the engine renderer.
"""
import hashlib
import io
import json
import os
import re
import shutil
import sys
import zipfile

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs7-tree'
VERSION_CODE = 17
VERSION_NAME = '0.1.9-fs7'

def fail(m):
    print('PATCH FAILED:', m); sys.exit(1)

def patch(path, old, new, label, count=1):
    s = open(path, encoding='utf-8').read()
    if s.count(old) != count:
        fail(f'{label}: expected {count} anchor(s), found {s.count(old)}')
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print('patched:', label)

FS6_BLOCK = ('mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
             'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\n'
             'snd_mix_async 1\\nmod_load_mesh_async 1\\nmod_load_vcollide_async 1\\n'
             'mod_load_anims_async 1\\n'
             'r_threaded_client_shadow_manager 1\\nr_threaded_particles 1\\n'
             'r_threaded_renderables 1\\n'
             'mat_trilinear 1\\nmat_forceaniso 2\\nmat_filterlightmaps 1\\n'
             'mat_picmip 0\\nmat_mipmaptextures 1\\ncl_showfps 2\\n')

FS7_BLOCK = ('mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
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

# -------------------------------------------------------- 1. smali cfg
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
patch(ra, f'const-string p1, "{FS6_BLOCK}"',
      f'const-string p1, "{FS7_BLOCK}"', 'RuntimeAssets cfg block fs6 -> fs7')

# ------------------------------------------------- 2. echo + versions
patch(ra, 'echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs6 code=16',
      f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}',
      'RuntimeAssets flavor echo -> fs7')

yml = open(f'{TREE}/apktool.yml').read()
if 'versionInfo:' in yml:
    yml = re.sub(r'versionCode: \d+', f'versionCode: {VERSION_CODE}', yml)
    yml = re.sub(r"versionName: '?[^'\n]*'?", f"versionName: '{VERSION_NAME}'", yml)
else:
    yml += f"\nversionInfo:\n  versionCode: {VERSION_CODE}\n  versionName: '{VERSION_NAME}'\n"
open(f'{TREE}/apktool.yml', 'w').write(yml)
print(f'apktool.yml versionInfo -> {VERSION_CODE}/{VERSION_NAME}')

mp = f'{TREE}/AndroidManifest.xml'
ms = open(mp, encoding='utf-8').read()
anchor = '<manifest xmlns:android="http://schemas.android.com/apk/res/android"'
if 'android:versionCode' not in ms:
    assert ms.count(anchor) == 1
    ms = ms.replace(anchor, anchor +
                    f' android:versionCode="{VERSION_CODE}"'
                    f' android:versionName="{VERSION_NAME}"')
    open(mp, 'w', encoding='utf-8').write(ms)
    print(f'manifest attrs -> {VERSION_CODE}/{VERSION_NAME}')
else:
    ms = re.sub(r'android:versionCode="\d+"', f'android:versionCode="{VERSION_CODE}"', ms)
    ms = re.sub(r'android:versionName="[^"]*"', f'android:versionName="{VERSION_NAME}"', ms)
    open(mp, 'w', encoding='utf-8').write(ms)
    print(f'manifest attrs updated -> {VERSION_CODE}/{VERSION_NAME}')

# ---------------------------------------- 3. runtime.zip cfg entry
base_zip = zipfile.ZipFile(f'{TREE}/assets/runtime.zip')
cfg_arc = 'cfg/android_first_run.cfg'
base_cfg = base_zip.read(cfg_arc).decode('utf-8')

FS6_LINES = ('mat_queue_mode 0\nmat_vsync 1\nmat_antialias 0\n'
             'mat_autosave_glshaders 1\nmat_autoload_glshaders 1\n'
             'snd_mix_async 1\nmod_load_mesh_async 1\nmod_load_vcollide_async 1\n'
             'mod_load_anims_async 1\n'
             'r_threaded_client_shadow_manager 1\nr_threaded_particles 1\n'
             'r_threaded_renderables 1\n'
             'mat_trilinear 1\nmat_forceaniso 2\nmat_filterlightmaps 1\n'
             'mat_picmip 0\nmat_mipmaptextures 1\ncl_showfps 2\n')
FS7_LINES = ('mat_queue_mode 0\nmat_vsync 1\nmat_antialias 0\n'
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

if FS6_LINES in base_cfg:
    new_cfg = base_cfg.replace(FS6_LINES, FS7_LINES)
    print('zip-cfg fs6 block -> fs7 (drop filterlightmaps/trilinear/forceaniso, add lighting+perf set)')
elif FS7_LINES in base_cfg:
    new_cfg = base_cfg
    print('zip-cfg already fs7 (idempotent)')
else:
    fail('fs6 zip-cfg block not found')
cfg_bytes = new_cfg.encode('utf-8')

out_zip = f'{WORK}/runtime-fs7.zip'
if os.path.exists(out_zip):
    os.remove(out_zip)
with zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
    for info in base_zip.infolist():
        data = cfg_bytes if info.filename == cfg_arc else base_zip.read(info.filename)
        zout.writestr(info, data)
print(f'runtime-fs7.zip: {len(base_zip.infolist())} entries')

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
                 'mat_hdr_level 0', 'mat_dynamic_tonemapping 0',
                 'mat_bloom_scalefactor_scalar 0.6',
                 'mat_reducefillrate 1', 'r_shadowrendertotexture 0']:
        assert want in lines, f'missing {want}'
    assert not any(('filterlightmaps' in l or 'trilinear' in l or
                    'forceaniso' in l or 'queue_mode 2' in l or 'vr_mainmenu' in l)
                   for l in lines)
    assert hashlib.sha256(z.read(cfg_arc)).hexdigest() == manifest[cfg_arc]
    assert len(z.namelist()) == len(base_zip.namelist())
print('zip integrity + cfg + manifest consistency: OK')

# smali matches zip semantics
sm = open(ra).read()
assert 'mat_bloom_scalefactor_scalar 0.6' in sm
assert 'filterlightmaps' not in sm
assert 'version=0.1.9-fs7 code=17' in sm
print('smali/zip semantics agreement: OK')
print('\nFS7 PATCH SET COMPLETE')
