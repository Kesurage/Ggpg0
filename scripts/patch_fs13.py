#!/usr/bin/env python3
"""fs13 patch — instrumentation build on fs12 (zero native changes).

Base: fresh apktool decode of SIGNED fs12. No native library is touched.

WHY: fs12 fixed the dark shadows (user confirms) but two complaints remain:
'lighting issues still persistent' and 'the lag'. Static analysis has ruled out
every concrete per-frame suspect I can find in the binaries and the fs12 log
(meter dead, no upload spam, glow occlusion unchanged since fs9, quarter-res
fp16 bloom chain is small). The remaining possibilities (fp16 lightmap sampling
cost on this 2-core Mali, scene-RT clamping artifacts, load-time texture churn)
cannot be separated without MEASUREMENTS from the user's device.

THE PATCH: append two console variables to the cfg the app writes at boot
(cfg/android_settings.cfg, built from the const-string in RuntimeAssets.smali):

  host_speeds 2   -> Source's built-in profiler. Every frame it prints ON SCREEN:
                     'NN fps -- inp(x.xx) sv(x.xx) cl(x.xx) render(x.xx)
                     snd(x.xx) cl_dll(x.xx) exec(x.xx) ents(N) ticks(N)'
                     That single line tells us WHERE the frame goes (render vs
                     client dll vs server vs sound) without another round trip.
  cl_showfps 2    -> already present; keep (smoothed fps on screen).

The user reads the numbers off the screen and reports them; with render(x) vs
cl_dll(x) in hand the next patch targets the actual hot spot. Turning it off
in-game: type 'host_speeds 0' in the console.

Everything else: versionCode 23 / 0.1.9-fs13, flavor echo updated, classes2-5
pinned to fs12 bytes, fs9 key (in-place update over fs12).
"""
import re
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs13-tree'
VERSION_CODE = 23
VERSION_NAME = '0.1.9-fs13'

OLD_CFG = ('mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\nmat_autosave_glshaders 1\\n'
           'mat_autoload_glshaders 1\\nsnd_mix_async 1\\nmod_load_mesh_async 1\\n'
           'mod_load_vcollide_async 1\\nmod_load_anims_async 1\\n'
           'r_threaded_client_shadow_manager 1\\nr_threaded_particles 1\\n'
           'r_threaded_renderables 1\\nmat_picmip 0\\nmat_mipmaptextures 1\\ncl_showfps 2\\n'
           'mat_bloom_scalefactor_scalar 0.6\\nmat_reducefillrate 1\\n'
           'r_shadowrendertotexture 0\\n')
NEW_CFG = OLD_CFG + 'host_speeds 2\\n'


def fail(m):
    print('PATCH FAILED:', m)
    sys.exit(1)


# ------------------------------------------------ cfg string in smali
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
s = open(ra, encoding='utf-8').read()
if s.count(OLD_CFG) != 1:
    fail(f'cfg anchor: found {s.count(OLD_CFG)} occurrences, expected 1')
s = s.replace(OLD_CFG, NEW_CFG)
open(ra, 'w', encoding='utf-8').write(s)
print('patched: RuntimeAssets cfg += host_speeds 2 (on-screen per-frame profiler)')

# ------------------------------------------------ versions + echo
patch = lambda old, new, label: None


def patch_str(old, new, label):
    global s
    s = open(ra, encoding='utf-8').read()
    if s.count(old) != 1:
        fail(f'{label}: anchor count {s.count(old)}')
    open(ra, 'w', encoding='utf-8').write(s.replace(old, new))
    print('patched:', label)


patch_str('echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs12 code=22',
          f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}',
          'RuntimeAssets flavor echo -> fs13')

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

# sanity: the fs12 meter patch must still be in the tree's libclient
LIB = f'{TREE}/lib/arm64-v8a/libclient.so'
e = Elf(bytearray(open(LIB, 'rb').read()))
if e.word(0x449e60) != 0x52800000:
    fail(f'fs12 meter patch missing in decoded libclient: {e.word(0x449e60):08x}')
print('decoded libclient carries the fs12 meter patch (movz w0,#0): OK')

# ------------------------------------------------ dex preservation
z12 = zipfile.ZipFile(f'{WORK}/Portal_2_Android_v0.1.9_fs12.apk')
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    open(f'{TREE}/{dex}', 'wb').write(z12.read(dex))
print('classes2-5.dex pinned to fs12 bytes')

print('\nFS13 PATCH COMPLETE')
