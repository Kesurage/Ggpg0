#!/usr/bin/env python3
"""fs6 patch set — FINAL BUILD: performance + texture quality + FPS counter.

Base: fs5-tree (launch flow byte-identical to fs1, fs4 perf hunks, autoexposure
off, new fs5 keystore lineage). fs6 keeps ALL of that and only touches:

1. RuntimeAssets cfg string (android_settings.cfg, applied EVERY launch):
   - keep fs5 set: mat_queue_mode 0 (Mali queue-2 corruption evidence),
     mat_vsync 1 (flicker fix), AA off, GL shader cache persist/autoload,
     async sound + model loads
   - ADD client threading: r_threaded_client_shadow_manager/particles/
     renderables 1 (real cvars confirmed in libclient.so; the fs2-era
     corruption was tied to mat_queue_mode 2, which stays 0)
   - ADD texture quality: mat_trilinear 1, mat_forceaniso 2,
     mat_filterlightmaps 1, mat_picmip 0, mat_mipmaptextures 1
   - ADD cl_showfps 2 (smoothed FPS counter in the corner, user request;
     opt-out: put +cl_showfps 0 in the launcher's launch-args box)
2. RuntimeAssets flavor echo -> fs6 (code 16).
3. apktool.yml version bump.
4. runtime.zip: fs5 base, single changed entry cfg/android_first_run.cfg
   (same block as (1)), pin + manifest regenerated.

Everything else byte-identical to fs5. Signed with the fs5 keystore so it
updates IN PLACE over fs5 (no uninstall, no shader-cache wipe this time).

FSR 1.2 / SGSR: NOT POSSIBLE as a cfg patch (no upscaler hook exists in this
engine: probe found no fsr/sgsr/r_screen/uberscan convars in any .so). Native
integration would mean injecting an ESSL upscale pass into togl's present
path inside libtogl.so — binary shader surgery on a "last build" is how you
ship a black screen. The honest 80%: render at a lower resolution and let
the panel scaler upsample - the launcher accepts -w/-h in launch args
(see release notes).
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
SRC_TREE = f'{WORK}/fs5-tree'
TREE = f'{WORK}/fs6-tree'
VERSION_CODE = 16
VERSION_NAME = '0.1.9-fs6'

def fail(m):
    print('PATCH FAILED:', m); sys.exit(1)

def patch(path, old, new, label, count=1):
    s = open(path, encoding='utf-8').read()
    if s.count(old) != count:
        fail(f'{label}: expected {count} anchor(s), found {s.count(old)}')
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print('patched:', label)

FS5_BLOCK = ('mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
             'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\n'
             'snd_mix_async 1\\nmod_load_mesh_async 1\\nmod_load_vcollide_async 1\\n'
             'mod_load_anims_async 1\\n')
FS6_BLOCK = (FS5_BLOCK +
             'r_threaded_client_shadow_manager 1\\n'
             'r_threaded_particles 1\\n'
             'r_threaded_renderables 1\\n'
             'mat_trilinear 1\\n'
             'mat_forceaniso 2\\n'
             'mat_filterlightmaps 1\\n'
             'mat_picmip 0\\n'
             'mat_mipmaptextures 1\\n'
             'cl_showfps 2\\n')

# -------------------------------------------------- fresh tree from fs5
if os.path.exists(TREE):
    shutil.rmtree(TREE)
shutil.copytree(SRC_TREE, TREE)
print('tree copied fs5-tree ->', TREE)

# ---------------------------------------- 1. RuntimeAssets cfg string
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
patch(ra,
      f'const-string p1, "{FS5_BLOCK}"',
      f'const-string p1, "{FS6_BLOCK}"',
      'RuntimeAssets cfg block fs5 -> fs6')

# ------------------------------------------------ 2. echo + 3. version
patch(ra,
      'echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs5 code=15',
      f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}',
      'RuntimeAssets flavor echo -> fs6')
yml = open(f'{TREE}/apktool.yml').read()
yml2 = re.sub(r'versionCode: \d+', f'versionCode: {VERSION_CODE}', yml)
yml2 = re.sub(r"versionName: '?[^'\n]*'?", f"versionName: '{VERSION_NAME}'", yml2)
if yml2 == yml:
    fail('apktool.yml version patterns not found')
open(f'{TREE}/apktool.yml', 'w').write(yml2)
print(f'apktool.yml -> {VERSION_CODE}/{VERSION_NAME}')

# NOTE: apktool 3.0.3 takes versionCode/versionName for the BUILT manifest
# from the decoded manifest's own attributes (restored from the source APK's
# binary manifest), NOT from apktool.yml — yml edits alone are inert
# (verified: fs6 build came out 15/fs5 despite yml saying 16/fs6). Fix: write
# the attrs into the decoded manifest's opening tag.
mp = f'{TREE}/AndroidManifest.xml'
ms = open(mp, encoding='utf-8').read()
anchor = '<manifest xmlns:android="http://schemas.android.com/apk/res/android"'
if f'android:versionCode="{VERSION_CODE}"' not in ms:
    assert ms.count(anchor) == 1
    ms = ms.replace(anchor, anchor +
                    f' android:versionCode="{VERSION_CODE}"'
                    f' android:versionName="{VERSION_NAME}"')
    open(mp, 'w', encoding='utf-8').write(ms)
    print(f'manifest attrs -> {VERSION_CODE}/{VERSION_NAME}')

# ------------------------------- 4. runtime.zip: fs5 base + only the cfg changed
base_zip = zipfile.ZipFile(f'{TREE}/assets/runtime.zip')
cfg_arc = 'cfg/android_first_run.cfg'
base_cfg = base_zip.read(cfg_arc).decode('utf-8')
FS5_LINES = ('mat_queue_mode 0\nmat_vsync 1\nmat_antialias 0\n'
             'mat_autosave_glshaders 1\nmat_autoload_glshaders 1\n'
             'snd_mix_async 1\nmod_load_mesh_async 1\nmod_load_vcollide_async 1\n'
             'mod_load_anims_async 1\n')
FS6_LINES = ('mat_queue_mode 0\nmat_vsync 1\nmat_antialias 0\n'
             'mat_autosave_glshaders 1\nmat_autoload_glshaders 1\n'
             'snd_mix_async 1\nmod_load_mesh_async 1\nmod_load_vcollide_async 1\n'
             'mod_load_anims_async 1\n'
             'r_threaded_client_shadow_manager 1\n'
             'r_threaded_particles 1\n'
             'r_threaded_renderables 1\n'
             'mat_trilinear 1\n'
             'mat_forceaniso 2\n'
             'mat_filterlightmaps 1\n'
             'mat_picmip 0\n'
             'mat_mipmaptextures 1\n'
             'cl_showfps 2\n')
if FS5_LINES in base_cfg:
    new_cfg = base_cfg.replace(FS5_LINES, FS6_LINES)
    print('zip-cfg perf block -> fs6 (threading + filtering + cl_showfps)')
elif FS6_LINES in base_cfg:
    new_cfg = base_cfg
    print('zip-cfg already fs6 (idempotent)')
else:
    fail('fs5 zip-cfg block not found')
cfg_bytes = new_cfg.encode('utf-8')

out_zip = f'{WORK}/runtime-fs6.zip'
if os.path.exists(out_zip):
    os.remove(out_zip)
with zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
    for info in base_zip.infolist():
        data = cfg_bytes if info.filename == cfg_arc else base_zip.read(info.filename)
        zout.writestr(info, data)
print(f'runtime-fs6.zip: {len(base_zip.infolist())} entries (fs5 base, cfg-only diff)')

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
    got = z.read(cfg_arc).decode()
    lines = [l.strip() for l in got.splitlines()]
    for want in ['mat_queue_mode 0', 'mat_vsync 1', 'mat_autosave_glshaders 1',
                 'r_threaded_particles 1', 'mat_forceaniso 2', 'mat_picmip 0',
                 'cl_showfps 2', 'mat_trilinear 1', 'mat_filterlightmaps 1']:
        assert want in lines, f'missing {want}'
    assert not any('vr_mainmenu' in l or 'queue_mode 2' in l for l in lines)
    assert hashlib.sha256(z.read(cfg_arc)).hexdigest() == manifest[cfg_arc]
    assert len(z.namelist()) == len(base_zip.namelist())
print('zip integrity + cfg + manifest consistency: OK')

# smali string matches zip cfg semantics
assert 'cl_showfps 2' in open(ra).read()
assert 'vr_mainmenu' not in open(ra).read()
print('\nFS6 PATCH SET COMPLETE')
