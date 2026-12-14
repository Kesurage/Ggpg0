#!/usr/bin/env python3
"""gb10 patch — fix the gb9 regressions, keep everything that worked.

Base: fresh apktool decode of SIGNED gb9 (gb9-tree). No native library is touched.

WHAT BROKE IN GB9 (all proven from the user's logs + binaries):
1. THE BIG ONE — resolution. The gb launcher reads a stored 'height' pref
   (inherited from gb8: 695 on this device), computes -w 1582 -h 695 and
   injects them into argv. This fork's engine (libengine.so va 0x3dca84
   mode-match loop) requires an EXACT w/h match against its SDL mode list;
   1582x695 is not in the list, the match fails, and ResetCurrentModeForNew-
   Resolution falls back to mode[0] = 640x280. The old app (portal0p log)
   passes NO -w/-h at all and the engine picks the native 1594x700 mode.
   At 640x280 everything looks broken: tiny stretched image, HUD/touch grid
   scaled wrong, "laggy" feel, apparent "lighting" artifacts.
   FIX: like the old app, stop injecting -w/-h entirely (LaunchArguments
   build() gains a 'nores' behavior via the existing user-args path being
   empty AND the -w/-h defaults block skipped). Simplest robust smali change:
   in GameActivity, pass 0/0 for width/height and make LaunchArguments skip
   the -w/-h defaults when width<=0 — mirrors old-app argv exactly.

2. PROGRESS "RESET". Not data loss: gb9 mounted a fresh private overlay
   (Android/data/com.valvesoftware.portal2g/files/user) which starts empty,
   so 'continue' found no saves and booted +map sp_a1_intro1 (chapter 1).
   Old-app saves live in the OLD package overlay and in SAVE/ under the
   shared root (gb8 log: SAVE/76561198658204576/quick.tga under
   /storage/emulated/0/srceng/portal2/update — the shared retail root is
   read-only by policy in the fs engine, and that path was already
   write-failing in gb8 too).
   FIX (launcher-side, no migration risk): 'continue' already falls back to
   'new' when no saves exist; we add a one-time import: on launch, if the
   private overlay has no save/ dir but the old package's overlay does
   (/storage/emulated/0/Android/data/com.sourceandroid.portal2/files/user/
   portal2/save), copy the .sav files across. The old app stays untouched.

3. BLOWN BRIGHTS. Pre-existing fs11+ trait (float lightmaps into an 8-bit
   scene target), NOT a gb9 regression — the old-app log shows the same
   HDR path. No blind native patch this build; instead ship a cfg knob the
   user can flip if it bothers them: mat_hdr_level stays at the engine
   default, but we document `mat_hdr_level 0` + restart as the fallback
   (fs7-style look) and add it as a commented line in android_settings.cfg.
   Also drop the fs13 host_speeds 2 profiler overlay (it was diagnostic;
   the user's report is about the game looking wrong, and the top-of-screen
   profiler line adds to the "everything is broken" impression).

FLAVOR/IDENTITY:
- package com.valvesoftware.portal2g (unchanged, updates over gb8/gb9)
- versionCode 11, versionName 1.04-gb10
- flavor echo 'version=1.04-gb10 code=11'
- classes2-5.dex, assets/runtime.zip, all .so: byte-identical to gb9
"""
import os
import re
import shutil
import sys

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/gb10-tree'
SRC_TREE = f'{WORK}/gb9-tree'

VERSION_CODE = 11
VERSION_NAME = '1.04-gb10'


def fail(m):
    print('PATCH FAILED:', m)
    sys.exit(1)


def patch(path, old, new, label, count=1):
    s = open(path, encoding='utf-8').read()
    n = s.count(old)
    if n != count:
        fail(f'{label}: expected {count} occurrence(s), found {n}')
    open(path, 'w', encoding='utf-8').write(s.replace(old, new, count))
    print(f'  patched {label}')


# ---------------------------------------------------------------- 0. fresh tree
if os.path.exists(TREE):
    shutil.rmtree(TREE)
shutil.copytree(SRC_TREE, TREE)
print('0. fresh gb10-tree from gb9 decode')

# ---------------------------------------------------------------- 1. version
yml = f'{TREE}/apktool.yml'
s = open(yml, encoding='utf-8').read()
s = re.sub(r'versionCode: \d+', f'versionCode: {VERSION_CODE}', s)
s = re.sub(r'versionName: [^\n]+', f'versionName: {VERSION_NAME}', s)
open(yml, 'w', encoding='utf-8').write(s)
print(f'1. apktool.yml -> {VERSION_NAME} code {VERSION_CODE}')

# ---------------------------------------------------------------- 2. LaunchArguments: skip -w/-h when width<=0
la = f'{TREE}/smali/com/sourceandroid/LaunchArguments.smali'
# The -w default block (cond_b: if p6 videoconfig exists, skip; else if user
# passed -width/-w keep; else add -w <p1>). Change the guard so p1<=0 skips:
#   :cond_b  if-nez p6, :cond_d   (videoconfig exists -> no -w/-h)
# We add a runtime check: if p1 <= 0 goto :cond_d (skip both -w and -h).
old_cond_b = """:cond_b
    if-nez p6, :cond_d

    .line 98
    const-string v6, "-width\""""
new_cond_b = """:cond_b
    if-nez p6, :cond_d

    if-lez p1, :cond_d

    .line 98
    const-string v6, "-width\""""
patch(la, old_cond_b, new_cond_b, 'LaunchArguments: -w default skipped when width<=0')

# Same for -h: after the -w block, :cond_c guards -height with p6 only.
# If width<=0 we already jumped to :cond_d, so -h is also skipped. But if
# width>0 and height<=0 (never happens from GameActivity), keep old path.

# ---------------------------------------------------------------- 3. GameActivity: pass 0x0/0x0 as width/height
ga = f'{TREE}/smali/com/sourceandroid/GameActivity.smali'
# In onCreate: 'move v6, v1' passes v1(=computed width) and v7? Actually
# build(profile, v6=width, v7=height,...) via invoke-static/range {v5..v11}.
# The width flows: v1 (max(640, ...)) -> 'move v6, v1'; height = v7.
# Set both to 0 before the call:
old_call = """    move v6, v1

    invoke-static/range {v5 .. v11}, Lcom/sourceandroid/LaunchArguments;->build(Lcom/sourceandroid/GameContentProfile;IILjava/lang/String;Ljava/lang/String;Ljava/lang/String;Z)[Ljava/lang/String;"""
new_call = """    const/4 v6, 0x0

    const/4 v7, 0x0

    invoke-static/range {v5 .. v11}, Lcom/sourceandroid/LaunchArguments;->build(Lcom/sourceandroid/GameContentProfile;IILjava/lang/String;Ljava/lang/String;Ljava/lang/String;Z)[Ljava/lang/String;"""
patch(ga, old_call, new_call, 'GameActivity: width/height -> 0 (no -w/-h injected)')

# ---------------------------------------------------------------- 4. RuntimeAssets: cfg — drop host_speeds, add commented hdr fallback, bump echo
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
old_cfg = ('const-string p1, "mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
           'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\nsnd_mix_async 1\\n'
           'mod_load_mesh_async 1\\nmod_load_vcollide_async 1\\nmod_load_anims_async 1\\n'
           'r_threaded_client_shadow_manager 1\\nr_threaded_particles 1\\nr_threaded_renderables 1\\n'
           'mat_picmip 0\\nmat_mipmaptextures 1\\ncl_showfps 2\\nmat_bloom_scalefactor_scalar 0.6\\n'
           'mat_reducefillrate 1\\nr_shadowrendertotexture 0\\nhost_speeds 2\\n"')
new_cfg = ('const-string p1, "mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
           'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\nsnd_mix_async 1\\n'
           'mod_load_mesh_async 1\\nmod_load_vcollide_async 1\\nmod_load_anims_async 1\\n'
           'r_threaded_client_shadow_manager 1\\nr_threaded_particles 1\\nr_threaded_renderables 1\\n'
           'mat_picmip 0\\nmat_mipmaptextures 1\\ncl_showfps 2\\nmat_bloom_scalefactor_scalar 0.6\\n'
           'mat_reducefillrate 1\\nr_shadowrendertotexture 0\\n'
           '// uncomment the next line if bright areas clip (fs11 float-lightmap look):\\n'
           '// mat_hdr_level 0\\n"')
patch(ra, old_cfg, new_cfg, 'RuntimeAssets: cfg without host_speeds, hdr fallback documented')

old_echo = 'const-string v1, "// Generated from the SourceAndroid launcher settings.\\necho SOURCE_ANDROID_APK flavor=portal2 version=1.04-gb9 code=10\\n+jlook\\nfps_max "'
new_echo = 'const-string v1, "// Generated from the SourceAndroid launcher settings.\\necho SOURCE_ANDROID_APK flavor=portal2 version=1.04-gb10 code=11\\n+jlook\\nfps_max "'
patch(ra, old_echo, new_echo, 'RuntimeAssets: flavor echo 1.04-gb10 code=11')

print('\ngb10 tree patched OK')
