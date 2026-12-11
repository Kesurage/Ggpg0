#!/usr/bin/env python3
"""fs3 patch set for Portal 2 Android (ggpg0 fork).

Diagnosis basis: engine.log from the device (Mali-G57 MC2, Infinix X6882) and
binary inspection of this fork's native libs.

1. MAIN MENU (the fs2 regression): fs2 booted straight to the menu with
   vr_mainmenu 0 (SourceVR's menu system OFF) and no level loaded -> the menu
   had nothing to paint onto -> black/broken. The engine has a dedicated fix for
   exactly this: 'LIVEFIX9: load the menu background map when a boot lands with
   no level at all' driven by vr_mainmenu. fs3 enables it:
     vr_mainmenu 1
     vr_mainmenu_backdrop sp_a1_intro1
   The VRMENU strings confirm this menu provides New Game / Continue / Save Game
   / Load (save/%s.sav) / chapter select -- the 'save option' the user remembers
   from the Android source engine.
2. BLACK SPOTS: fs2's mat_queue_mode 2 (threaded material system) is reverted to
   0. Threaded material queues are a known corruption source on Mali GPUs, and
   the engine even has a 'MTR: begin-issued wait timed out after 2000 ms --
   demoting to mat_queue_mode 0' path (2s stalls = lag spikes).
3. FLICKER: (a) fs2's mat_vsync 0 is reverted to 1 (panel sync flicker);
   (b) autoexposure now defaults OFF. The device log shows
   GL_EXT_occlusion_query_boolean; the engine's own help text for
   p2_android_autoexposure says the loop 'will hunt' (brightness pulsing) when
   occlusion queries answer boolean -- the device does exactly that.
   The launcher checkbox default is flipped too, so cfg and UI stay consistent.
4. KEEP from fs2 (pure wins, no corruption risk):
   mat_autosave_glshaders / mat_autoload_glshaders (persistent shader cache ->
   no recompile stutter), snd_mix_async, mod_load_*_async (async model loading ->
   smoother level loads). Dropped: r_threaded_client_shadow_manager/particles/
   renderables experiments (together with queue_mode they caused black spots).
5. FIRST-RUN cfg mirrors the same values (fresh installs), with the flicker
   softener carried over.
6. PLACEHOLDER TEXTURES: 46 menu/console-UI textures probed at boot don't exist
   in PC Steam content (basemodui_* language sheets, community_bg1, config,
   extras, dlc1_endmovie ...). They render as black boxes when the engine does
   find them missing mid-frame; shipping tiny neutral placeholders in runtime.zip
   removes the filesystem-probe stalls AND the black boxes.
   Placeholder = 16x16 RGBA8888 VTF, neutral dark gray (menu blends over it).
"""
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zipfile

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs3-tree'
RT = f'{WORK}/runtime-rt'          # fs2's extracted runtime (already on disk)
VERSION_CODE = 13
VERSION_NAME = '0.1.9-fs3'

# convars kept from fs2 (verified present in this engine's binaries)
KEEP_FS2 = ('mat_autosave_glshaders 1\n'
            'mat_autoload_glshaders 1\n'
            'snd_mix_async 1\n'
            'mod_load_mesh_async 1\n'
            'mod_load_vcollide_async 1\n'
            'mod_load_anims_async 1\n')
CFG_BLOCK_SMALI = ('mat_queue_mode 0\\n'
                   'mat_vsync 1\\n'
                   'mat_antialias 0\\n'
                   + KEEP_FS2.replace('\n', '\\n')
                   + 'vr_mainmenu 1\\n'
                   'vr_mainmenu_backdrop sp_a1_intro1\\n')

def fail(m):
    print('PATCH FAILED:', m); sys.exit(1)

def patch(path, old, new, label, count=1):
    s = open(path, encoding='utf-8').read()
    if s.count(old) != count:
        fail(f'{label}: expected {count} occurrence(s) of the anchor, found {s.count(old)}')
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print('patched:', label)

# ---------------------------------------------------------------- fresh tree
if os.path.exists(TREE):
    shutil.rmtree(TREE)
shutil.copytree(f'{WORK}/fs2-decoded', TREE)
print('tree copied from fs2-decoded ->', TREE)

# keep classes2-5 byte-identical: swap smali dirs back to raw dex
RAW = f'{WORK}/extracted/Portal_2_Android_v0.1.9_src'
for d in ['smali_classes2', 'smali_classes3', 'smali_classes4', 'smali_classes5']:
    shutil.rmtree(os.path.join(TREE, d))
for i in range(2, 6):
    shutil.copy2(f'{RAW}/classes{i}.dex', TREE)
print('smali_classes2-5 replaced with raw dex')

# ------------------------------------------- 1. RuntimeAssets: perf + menu
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
patch(ra,
      'const-string p1, "mat_queue_mode 2\\nmat_vsync 0\\nmat_antialias 0\\n'
      'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\n'
      'r_threaded_client_shadow_manager 1\\nr_threaded_particles 1\\n'
      'r_threaded_renderables 1\\nsnd_mix_async 1\\nmod_load_mesh_async 1\\n'
      'mod_load_vcollide_async 1\\nmod_load_anims_async 1\\nvr_mainmenu 0\\n"',
      f'const-string p1, "{CFG_BLOCK_SMALI}"',
      'RuntimeAssets cfg block: queue0/vsync1 + menu enable')

# ------------------------------------------ 2. autoexposure default -> off
# cfg builder: flip default for this call only (v2 is shared; save/restore)
patch(ra,
      '''    .line 104
    const-string v1, "autoexposure"

    invoke-interface {p0, v1, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z''',
      '''    .line 104
    const-string v1, "autoexposure"

    const/4 v2, 0x0

    invoke-interface {p0, v1, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z

    const/4 v2, 0x1''',
      'RuntimeAssets cfg: autoexposure default off')

# launcher settings() checkbox: same save/restore pattern
lac = f'{TREE}/smali/com/sourceandroid/LauncherActivity.smali'
patch(lac,
      '''    const-string v8, "autoexposure"

    invoke-interface {v3, v8, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z''',
      '''    const-string v8, "autoexposure"

    const/4 v2, 0x0

    invoke-interface {v3, v8, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z

    const/4 v2, 0x1''',
      'Launcher settings: autoexposure checkbox default off')

# ------------------------------------------------- 3. version bump + flavor
patch(ra,
      'echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs2 code=12',
      f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}',
      'RuntimeAssets flavor echo -> fs3')
yml = f'{TREE}/apktool.yml'
s = open(yml).read()
s = re.sub(r'versionCode: \d+', f'versionCode: {VERSION_CODE}', s)
s = re.sub(r"versionName: '?[^'\n]*'?", f"versionName: '{VERSION_NAME}'", s)
open(yml, 'w').write(s)
print(f'apktool.yml -> {VERSION_CODE}/{VERSION_NAME}')

# --------------------------------------------------- 4. first-run cfg file
cfg_path = f'{RT}/cfg/android_first_run.cfg'
cfg = open(cfg_path, encoding='utf-8').read()
old = ('mat_queue_mode 2\n'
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
assert cfg.count(old) == 1, 'first_run perf block not found'
new = ('mat_queue_mode 0\n'
       'mat_vsync 1\n'
       'mat_antialias 0\n'
       + KEEP_FS2 +
       'vr_mainmenu 1\n'
       'vr_mainmenu_backdrop sp_a1_intro1\n')
cfg = cfg.replace(old, new)
cfg = cfg.replace('vr_mainmenu 0\n', '')   # drop trailing duplicate from fs2
open(cfg_path, 'w', encoding='utf-8').write(cfg)
print('cfg/android_first_run.cfg rewritten for fs3')

# ------------------------------------------------ 5. placeholder VTF pack
def vtf_placeholder(w=16, h=16, rgba=(38, 40, 44, 255)):
    """Minimal VTF 7.0 little-endian, RGBA8888, single mip, one frame."""
    hdr = bytearray(80)
    hdr[0:4] = b'VTF\x00'
    struct.pack_into('<2H', hdr, 4, 7, 0)          # version 7.0
    struct.pack_into('<I', hdr, 8, 80)              # header size
    struct.pack_into('<2H', hdr, 12, w, h)          # width, height
    struct.pack_into('<I', hdr, 16, 0x0000)        # flags: none
    hdr[20] = 1                                     # frames
    hdr[21] = 0                                     # first frame
    struct.pack_into('<3f', hdr, 24, 0.04, 0.04, 0.04)  # reflectivity (unused)
    struct.pack_into('<f', hdr, 36, 1.0)            # bump scale
    struct.pack_into('<2H', hdr, 40, 0, 0)          # no low-res thumbnail
    struct.pack_into('<I', hdr, 44, 0)              # format = RGBA8888
    # bytes 48-79: mip count(1), low-res format(0), rest zero
    hdr[48] = 1
    data = bytes(rgba) * (w * h)
    return bytes(hdr) + data

# every texture the device log showed the engine probing at menu boot
PLACEHOLDERS = [
    'materials/debug/debugluxelsnoalpha.vtf',
    'materials/basemodui_brazilian.vtf', 'materials/basemodui_bulgarian.vtf',
    'materials/basemodui_czech.vtf', 'materials/basemodui_danish.vtf',
    'materials/basemodui_dutch.vtf', 'materials/basemodui_english.vtf',
    'materials/basemodui_finnish.vtf', 'materials/basemodui_french.vtf',
    'materials/basemodui_german.vtf', 'materials/basemodui_greek.vtf',
    'materials/basemodui_hungarian.vtf', 'materials/basemodui_italian.vtf',
    'materials/basemodui_japanese.vtf', 'materials/basemodui_korean.vtf',
    'materials/basemodui_koreana.vtf', 'materials/basemodui_latam.vtf',
    'materials/basemodui_norwegian.vtf', 'materials/basemodui_pirate.vtf',
    'materials/basemodui_polish.vtf', 'materials/basemodui_portuguese.vtf',
    'materials/basemodui_romanian.vtf', 'materials/basemodui_russian.vtf',
    'materials/basemodui_schinese.vtf', 'materials/basemodui_spanish.vtf',
    'materials/basemodui_swedish.vtf', 'materials/basemodui_tchinese.vtf',
    'materials/basemodui_thai.vtf', 'materials/basemodui_turkish.vtf',
    'materials/basemodui_ukrainian.vtf', 'materials/basemodui_vietnamese.vtf',
    'materials/challenge_maplist.vtf', 'materials/community_bg1.vtf',
    'materials/config.vtf', 'materials/config_default.vtf',
    'materials/demoheader.vtf', 'materials/dlc1_endmovie.vtf',
    'materials/dlc1_endmovie_captions.vtf', 'materials/editoritems.vtf',
    'materials/extras.vtf', 'materials/game_sounds_dlc1_glados.vtf',
    'materials/game_sounds_dlc1_world.vtf', 'materials/game_sounds_dlc2_cave.vtf',
    'materials/game_sounds_editor.vtf', 'materials/game_sounds_manifest.vtf',
    'materials/game_sounds_music_dlc2.vtf',
]
for arc in PLACEHOLDERS:
    full = os.path.join(RT, arc)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'wb') as f:
        f.write(vtf_placeholder())
print(f'wrote {len(PLACEHOLDERS)} placeholder VTFs')

# ------------------------------------------------------ 6. repack runtime
entries = []
for root, _, files in os.walk(RT):
    for fn in files:
        full = os.path.join(root, fn)
        arc = os.path.relpath(full, RT).replace(os.sep, '/')
        if arc.startswith('assets/'):
            continue
        entries.append((arc, full))
entries.sort()
new_zip = f'{WORK}/runtime-fs3.zip'
if os.path.exists(new_zip):
    os.remove(new_zip)
with zipfile.ZipFile(new_zip, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for arc, full in entries:
        z.write(full, arc)
print(f'runtime.zip repacked: {len(entries)} entries')

digest = hashlib.sha256(open(new_zip, 'rb').read()).hexdigest()
with open(f'{TREE}/assets/runtime.sha256', 'w') as f:
    f.write(digest + '\n')
shutil.copy2(new_zip, f'{TREE}/assets/runtime.zip')
print('runtime.sha256 ->', digest)

# update manifest for every file we touched in runtime
manifest_path = f'{TREE}/assets/runtime-manifest.json'
manifest = json.load(open(manifest_path, encoding='utf-8'))
manifest['cfg/android_first_run.cfg'] = hashlib.sha256(open(cfg_path,'rb').read()).hexdigest()
for arc in PLACEHOLDERS:
    manifest[arc] = hashlib.sha256(open(os.path.join(RT, arc),'rb').read()).hexdigest()
json.dump(manifest, open(manifest_path, 'w'), indent=2, sort_keys=True)
print(f'manifest updated (+{len(PLACEHOLDERS)} placeholders, cfg)')

print('\nFS3 PATCH SET COMPLETE')
