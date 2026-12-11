#!/usr/bin/env python3
"""fs4 patch set — fixes the fs3 crash (invalid bytecode + malformed placeholder VTFs).

fs3 shipped two bugs, found by decoding the signed fs3 APK:
1. FATAL: in both autoexposure patches, 'const/4 v2, 0x1' was inserted BETWEEN
   invoke-interface and move-result. Dalvik requires move-result to immediately
   follow its invoke; ART verification of the whole class fails -> the launcher
   crashed before starting the engine (the user's engine.log stayed stale,
   byte-identical to the pre-fs3 session -- the engine never ran).
2. LATENT: the 46 placeholder VTFs were malformed (VTF version is uint32[2],
   misread as uint16[2] -> files declared version 7.80 / headerSize 16 / width 0).
   The engine would have rejected every one. Dropped entirely in fs4: those
   textures are console-edition UI assets the engine only probes; it logs
   'couldn't find' and continues (proven benign: the sibling app's menu works
   with the same probes).

fs4 keeps every fs3 fix with valid code:
- vr_mainmenu 1 + vr_mainmenu_backdrop sp_a1_intro1 (SourceVR menu + LIVEFIX9
  backdrop: New Game / Continue / Save / Load / chapters)
- mat_queue_mode 0, mat_vsync 1 (fs2 regressions reverted: black spots, flicker)
- autoexposure defaults OFF (cfg builder + launcher checkbox) -- Mali boolean
  occlusion queries make the exposure loop hunt
- fs2 wins kept: glshader cache persist/autoload, async sound, async model loads

runtime.zip is rebuilt from the fs2 BASE tree with ONLY the cfg changed: the
launcher's identity check re-extracts just what differs, no new entries exist,
and the hash pin matches the new zip.
"""
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zipfile

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs4-tree'
FS2_APK = f'{WORK}/fs2.apk'
VERSION_CODE = 14
VERSION_NAME = '0.1.9-fs4'

def fail(m):
    print('PATCH FAILED:', m); sys.exit(1)

def patch(path, old, new, label, count=1):
    s = open(path, encoding='utf-8').read()
    if s.count(old) != count:
        fail(f'{label}: expected {count} anchor(s), found {s.count(old)}')
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print('patched:', label)

# -------------------------------------------------- fresh tree from fs2 decode
if os.path.exists(TREE):
    shutil.rmtree(TREE)
shutil.copytree(f'{WORK}/fs2-decoded', TREE)
print('tree copied fs2-decoded ->', TREE)

# classes2-5 stay raw dex (identical across fs1/fs2; keeps build fast & safe)
for i in range(2, 6):
    shutil.copy2(f'{WORK}/extracted/Portal_2_Android_v0.1.9_src/classes{i}.dex',
                 f'{TREE}/classes{i}.dex')
for d in ['smali_classes2', 'smali_classes3', 'smali_classes4', 'smali_classes5']:
    shutil.rmtree(os.path.join(TREE, d))
print('smali_classes2-5 replaced with raw dex')

# --------------------------------------------- 1. cfg block: menu + reverts
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
patch(ra,
      'const-string p1, "mat_queue_mode 2\\nmat_vsync 0\\nmat_antialias 0\\n'
      'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\n'
      'r_threaded_client_shadow_manager 1\\nr_threaded_particles 1\\n'
      'r_threaded_renderables 1\\nsnd_mix_async 1\\nmod_load_mesh_async 1\\n'
      'mod_load_vcollide_async 1\\nmod_load_anims_async 1\\nvr_mainmenu 0\\n"',
      'const-string p1, "mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
      'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\n'
      'snd_mix_async 1\\nmod_load_mesh_async 1\\n'
      'mod_load_vcollide_async 1\\nmod_load_anims_async 1\\n'
      'vr_mainmenu 1\\nvr_mainmenu_backdrop sp_a1_intro1\\n"',
      'RuntimeAssets cfg block (queue0/vsync1 + menu, valid)')

# -------------------------- 2. autoexposure default off, VALID ordering both sites
patch(ra,
      '''    const-string v1, "autoexposure"

    invoke-interface {p0, v1, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z

    move-result v1''',
      '''    const-string v1, "autoexposure"

    const/4 v2, 0x0

    invoke-interface {p0, v1, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z

    move-result v1

    const/4 v2, 0x1''',
      'RuntimeAssets autoexposure default off (move-result adjacency fixed)')

lac = f'{TREE}/smali/com/sourceandroid/LauncherActivity.smali'
patch(lac,
      '''    const-string v8, "autoexposure"

    invoke-interface {v3, v8, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z

    move-result v8''',
      '''    const-string v8, "autoexposure"

    const/4 v2, 0x0

    invoke-interface {v3, v8, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z

    move-result v8

    const/4 v2, 0x1''',
      'LauncherActivity autoexposure checkbox default off (adjacency fixed)')

# ---------------------------------------------------- 3. version bump fs4/14
patch(ra,
      'echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs2 code=12',
      f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}',
      'RuntimeAssets flavor echo -> fs4')
s = open(f'{TREE}/apktool.yml').read()
s = re.sub(r'versionCode: \d+', f'versionCode: {VERSION_CODE}', s)
s = re.sub(r"versionName: '?[^'\n]*'?", f"versionName: '{VERSION_NAME}'", s)
open(f'{TREE}/apktool.yml', 'w').write(s)
print(f'apktool.yml -> {VERSION_CODE}/{VERSION_NAME}')

# ------------------------------- 4. runtime.zip: fs2 BASE + only the cfg changed
# Extract fs2's runtime.zip to a scratch dir, patch ONLY cfg/android_first_run.cfg,
# repack preserving every other entry byte-for-byte.
scratch = f'{WORK}/fs4-rt'
if os.path.exists(scratch):
    shutil.rmtree(scratch)
os.makedirs(scratch)

base_zip = zipfile.ZipFile(FS2_APK)
base_rt = zipfile.ZipFile(io.BytesIO(base_zip.read('assets/runtime.zip')))
base_cfg = base_rt.read('cfg/android_first_run.cfg').decode('utf-8')
old_block = ('mat_queue_mode 2\n'
             'mat_vsync 0\n'
             'mat_antialias 0\n'
             'mat_autosave_glshaders 1\n'
             'mat_autoload_glshaders 1\n'
             'r_threaded_client_shadow_manager 1\n'
             'r_threaded_particles 1\n'
             'r_threaded_renderables 1\n'
             'snd_mix_async 1\n'
             'mod_load_mesh_async 1\n'
             'mod_load_vcollide_async 1\n'
             'mod_load_anims_async 1\n')
assert base_cfg.count(old_block) == 1, 'fs2 cfg perf block not found'
new_block = ('mat_queue_mode 0\n'
             'mat_vsync 1\n'
             'mat_antialias 0\n'
             'mat_autosave_glshaders 1\n'
             'mat_autoload_glshaders 1\n'
             'snd_mix_async 1\n'
             'mod_load_mesh_async 1\n'
             'mod_load_vcollide_async 1\n'
             'mod_load_anims_async 1\n'
             'vr_mainmenu 1\n'
             'vr_mainmenu_backdrop sp_a1_intro1\n')
new_cfg = base_cfg.replace(old_block, new_block)
# fs2 also had vr_mainmenu 0 as a standalone line near the end; drop it
new_cfg = new_cfg.replace('vr_mainmenu 0\n', '')
assert 'vr_mainmenu 0' not in new_cfg, 'stale vr_mainmenu 0 left in cfg'
open(f'{scratch}/android_first_run.cfg.new', 'w', encoding='utf-8').write(new_cfg)

# Repack: preserve every fs2 entry's order/metadata (no re-compression, no
# re-ordering), only swapping the cfg entry's data.
out_zip_path = f'{WORK}/runtime-fs4.zip'
if os.path.exists(out_zip_path):
    os.remove(out_zip_path)
cfg_arc = 'cfg/android_first_run.cfg'
cfg_bytes = open(f'{scratch}/android_first_run.cfg.new', 'rb').read()
n_entries = 0
with zipfile.ZipFile(out_zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
    for info in base_rt.infolist():
        n_entries += 1
        data = cfg_bytes if info.filename == cfg_arc else base_rt.read(info.filename)
        zout.writestr(info, data)
print(f'runtime-fs4.zip: {n_entries} entries (fs2 base, cfg-only diff)')

# hash pin (APK asset) must match the new zip; .identity file on device drives
# re-extraction when the pin changes -- formats identical to fs2
digest = hashlib.sha256(open(out_zip_path, 'rb').read()).hexdigest()
open(f'{TREE}/assets/runtime.sha256', 'w').write(digest + '\n')
shutil.copy2(out_zip_path, f'{TREE}/assets/runtime.zip')
print('runtime.sha256 ->', digest)

# runtime-manifest.json is a SEPARATE APK asset (build audit only; no smali
# reads it). Update the cfg entry's per-file hash, keep fs2's exact formatting.
manifest_bytes = base_zip.read('assets/runtime-manifest.json')
manifest = json.loads(manifest_bytes)
old_cfg_hash = manifest.get(cfg_arc)
manifest[cfg_arc] = hashlib.sha256(cfg_bytes).hexdigest()
new_manifest = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode('utf-8')
# formatting check against fs2's own bytes (2-space indent, sorted, trailing NL)
if json.dumps(json.loads(manifest_bytes), indent=2, sort_keys=True).encode() + b'\n' != manifest_bytes:
    print('NOTE: fs2 manifest formatting differs from python default; keeping '
          'semantic content only')
open(f'{TREE}/assets/runtime-manifest.json', 'wb').write(new_manifest)
print('manifest cfg hash:', old_cfg_hash[:12], '->', manifest[cfg_arc][:12])

# sanity: zip parses, cfg correct, entry set unchanged
with zipfile.ZipFile(out_zip_path) as z:
    assert z.testzip() is None, 'zip CRC check failed'
    assert set(z.namelist()) == set(base_rt.namelist()), 'entry set changed'
    got = z.read(cfg_arc).decode()
    lines = [l.strip() for l in got.splitlines()]
    assert 'vr_mainmenu 1' in lines and 'vr_mainmenu_backdrop sp_a1_intro1' in lines
    assert not any(l.startswith('vr_mainmenu 0') for l in lines)
    assert 'mat_queue_mode 0' in lines and 'mat_vsync 1' in lines
    assert not any('queue_mode 2' in l or 'r_threaded_' in l for l in lines)
    assert hashlib.sha256(z.read(cfg_arc)).hexdigest() == manifest[cfg_arc]
print('zip integrity + cfg + manifest consistency: OK')

print('\nFS4 PATCH SET COMPLETE')
