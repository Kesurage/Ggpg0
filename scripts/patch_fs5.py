#!/usr/bin/env python3
"""fs5 patch set — restore the WORKING launch behavior, keep the fs4 perf wins.

The menu story, finally understood:
- This engine family (Android Source "console" build, no libsourcevr.so shipped
  in EITHER the sibling app or ours) has NO in-engine main menu. The launcher
  UI *is* the menu. The sibling app's "menu" people praise is its own native
  launcher, not an engine menu.
- fs2 removed the +map default expecting an engine menu to appear -> the user
  got a black screen instead ("bare" engine boot renders nothing without a
  map). fs3/fs4 then chased vr_mainmenu (a SourceVR convar; sourcevr.so is
  missing, so the convar is inert) -> also nothing.
- fs5 restores fs1's launch behavior exactly: Play ("continue") boots the
  latest save (or campaign start if none), "new" boots chapter 1, host still
  injects +map mp_coop_start. Everything else is untouched fs1 behavior.

Kept from fs4 (all smali-level, all verified valid bytecode):
- cfg block: mat_queue_mode 0 (Mali corruption), mat_vsync 1 (flicker),
  shader-cache persist/autoload, async sound + model loading.
  vr_mainmenu lines REMOVED entirely (dead convar — sourcevr.so absent).
- autoexposure default OFF at both sites (cfg builder + checkbox), with the
  fs4 instruction ordering (const BEFORE invoke; restore AFTER move-result).
- light-flicker softener 0.25 -> 0.05.
- version 0.1.9-fs5 / code 15.

runtime.zip: rebuilt from fs2-base? No — from the fs1 APK's runtime.zip
(fs1's cfg still has mat_queue_mode 0 etc.), patched cfg only, keeping every
other entry byte-identical, same as the fs4 approach. Pin + manifest updated.

NOTE on runtime extraction: RuntimeAssets re-extracts runtime.zip when the
pin in assets/runtime.sha256 differs from the .identity file on device, so
existing fs4 installs pick up the fs5 cfg automatically. (No reinstall of
game content is involved — runtime.zip is launcher-owned, ~1 MB.)
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs5-tree'
SRC_DECODE = f'{WORK}/fs1-full'            # FULL decode of fs1 (with res/)
FS1_APK = f'{WORK}/fs1.apk'
VERSION_CODE = 15
VERSION_NAME = '0.1.9-fs5'

def fail(m):
    print('PATCH FAILED:', m); sys.exit(1)

def patch(path, old, new, label, count=1):
    s = open(path, encoding='utf-8').read()
    if s.count(old) != count:
        fail(f'{label}: expected {count} anchor(s), found {s.count(old)}')
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print('patched:', label)

# -------------------------------------------------- fresh tree from fs1 decode
if os.path.exists(TREE):
    shutil.rmtree(TREE)
shutil.copytree(SRC_DECODE, TREE)
print('tree copied fs1-full ->', TREE)

# classes2-5 stay raw dex (byte-identical across all forks; keeps build fast)
for d in ['smali_classes2', 'smali_classes3', 'smali_classes4', 'smali_classes5']:
    shutil.rmtree(os.path.join(TREE, d))
# Pull classes2-5.dex out of the fs1 APK and drop them into the tree directly;
# apktool b keeps root-level *.dex files as-is.
with zipfile.ZipFile(FS1_APK) as z:
    for i in range(2, 6):
        z.extract(f'classes{i}.dex', TREE)
print('classes2-5.dex dropped in from fs1 APK (byte-identical)')

# ------------------------------------------------ 1. RuntimeAssets: cfg block
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
patch(ra,
      'const-string p1, "mat_queue_mode 0\\nvr_mainmenu 0\\nmat_antialias 0\\nmat_vsync 1\\n"',
      'const-string p1, "mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
      'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\n'
      'snd_mix_async 1\\nmod_load_mesh_async 1\\nmod_load_vcollide_async 1\\n'
      'mod_load_anims_async 1\\n"',
      'RuntimeAssets cfg block (fs4 perf set, no vr_mainmenu)')

# --------------------------------------- 2. autoexposure off (both sites, valid)
patch(ra,
      '''    const-string v1, "autoexposure"

    invoke-interface {p0, v1, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z

    move-result v1''',
      '''    const-string v1, "autoexposure"

    const/4 v2, 0x0

    invoke-interface {p0, v1, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z

    move-result v1

    const/4 v2, 0x1''',
      'RuntimeAssets autoexposure default off (adjacency-valid)')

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
      'LauncherActivity autoexposure checkbox default off (adjacency-valid)')

# ------------------------------------------------ 3. flicker + version echo
patch(ra, 'const-string p0, "0.25"', 'const-string p0, "0.05"',
      'light-flicker softener 0.25->0.05')
patch(ra,
      'echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9 code=10',
      f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}',
      'RuntimeAssets flavor echo -> fs5')
s = open(f'{TREE}/apktool.yml').read()
s = re.sub(r'versionCode: \d+', f'versionCode: {VERSION_CODE}', s)
s = re.sub(r"versionName: '?[^'\n]*'?", f"versionName: '{VERSION_NAME}'", s)
open(f'{TREE}/apktool.yml', 'w').write(s)
print(f'apktool.yml -> {VERSION_CODE}/{VERSION_NAME}')

# ------------------------------- 4. runtime.zip: fs1 base + only the cfg changed
base_zip = zipfile.ZipFile(FS1_APK)
base_rt = zipfile.ZipFile(io.BytesIO(base_zip.read('assets/runtime.zip')))
base_cfg = base_rt.read('cfg/android_first_run.cfg').decode('utf-8')
# Actual fs1 zip-cfg layout (verified): 'mat_queue_mode 0\nmat_antialias 0\n
# mat_vsync 1\n' as a contiguous block; 'vr_mainmenu 0\n' further down.
old_zip_block = 'mat_queue_mode 0\nmat_antialias 0\nmat_vsync 1\n'
if old_zip_block in base_cfg:
    new_zip_block = ('mat_queue_mode 0\n'
                     'mat_vsync 1\n'
                     'mat_antialias 0\n'
                     'mat_autosave_glshaders 1\n'
                     'mat_autoload_glshaders 1\n'
                     'snd_mix_async 1\n'
                     'mod_load_mesh_async 1\n'
                     'mod_load_vcollide_async 1\n'
                     'mod_load_anims_async 1\n')
    new_cfg = base_cfg.replace(old_zip_block, new_zip_block)
    new_cfg = new_cfg.replace('vr_mainmenu 0\n', '')  # dead convar, drop it
    print('fs1 zip-cfg perf block -> fs5 (vr_mainmenu line dropped)')
elif ('mat_queue_mode 0\nmat_vsync 1\n' in base_cfg and
      'vr_mainmenu' not in base_cfg):
    new_cfg = base_cfg  # already in fs5 shape (idempotent)
    print('zip-cfg already in fs5 shape')
else:
    fail('fs1 zip-cfg perf block not found')
assert 'vr_mainmenu' not in new_cfg, 'vr_mainmenu must be gone'
assert 'r_threaded_' not in new_cfg, 'fs2 threaded regressions must be gone'
cfg_arc = 'cfg/android_first_run.cfg'
cfg_bytes = new_cfg.encode('utf-8')

out_zip = f'{WORK}/runtime-fs5.zip'
if os.path.exists(out_zip):
    os.remove(out_zip)
n_entries = 0
with zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
    for info in base_rt.infolist():
        n_entries += 1
        data = cfg_bytes if info.filename == cfg_arc else base_rt.read(info.filename)
        zout.writestr(info, data)
print(f'runtime-fs5.zip: {n_entries} entries (fs1 base, cfg-only diff)')

digest = hashlib.sha256(open(out_zip_path := out_zip, 'rb').read()).hexdigest()
open(f'{TREE}/assets/runtime.sha256', 'w').write(digest + '\n')
shutil.copy2(out_zip, f'{TREE}/assets/runtime.zip')
print('runtime.sha256 ->', digest)

manifest_bytes = base_zip.read('assets/runtime-manifest.json')
manifest = json.loads(manifest_bytes)
manifest[cfg_arc] = hashlib.sha256(cfg_bytes).hexdigest()
new_manifest = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode('utf-8')
open(f'{TREE}/assets/runtime-manifest.json', 'wb').write(new_manifest)
print('manifest cfg hash ->', manifest[cfg_arc][:16])

# sanity
with zipfile.ZipFile(out_zip) as z:
    assert z.testzip() is None
    assert set(z.namelist()) == set(base_rt.namelist())
    got = z.read(cfg_arc).decode()
    lines = [l.strip() for l in got.splitlines()]
    assert 'mat_queue_mode 0' in lines and 'mat_vsync 1' in lines
    assert 'mat_autosave_glshaders 1' in lines and 'mat_autoload_glshaders 1' in lines
    assert not any('vr_mainmenu' in l or 'queue_mode 2' in l or 'r_threaded_' in l
                   for l in lines)
    assert hashlib.sha256(z.read(cfg_arc)).hexdigest() == manifest[cfg_arc]
print('zip integrity + cfg + manifest consistency: OK')

# LaunchArguments + LauncherActivity launch flow: NOT patched (fs1 originals,
# byte-identical to upstream). Verified in verify_fs5.py against fs1.
print('\nFS5 PATCH SET COMPLETE')
