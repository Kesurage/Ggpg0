#!/usr/bin/env python3
"""fs8 build: fs7 APK + patched libtogl.so (PR#461 lightmap fix) -> fs8 APK.

Steps:
1. fresh full decode of the signed fs7 APK (text manifest, resources intact)
2. drop in libtogl-fs8.so (patched by patch_fs8_libtogl.py, verified there)
3. versionCode 18 / 0.1.9-fs8 in manifest attrs + apktool.yml versionInfo
4. RuntimeAssets echo line fs7->fs8 code=18 (cfg block unchanged from fs7 —
   the fs7 cfg stays correct for the fixed engine)
5. preserve fs1 classes2-5.dex at tree top level (dex identity with fs1-fs7)
6. build, zipalign, sign with the fs5 key (in-place update over fs7)
"""
import re
import struct
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')

WORK = '/home/z/my-project/work'
FS7 = f'{WORK}/Portal_2_Android_v0.1.9_fs7.apk'
TREE = f'{WORK}/fs8-tree'
TOGLESRC = f'{WORK}/libtogl-fs8.so'
VERSION_CODE, VERSION_NAME = 18, '0.1.9-fs8'


def fail(m):
    print('BUILD FAILED:', m)
    sys.exit(1)


import subprocess


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        fail(' '.join(cmd[:3]))
    return r.stdout


# 1. fresh decode
import shutil, os
if os.path.exists(TREE):
    shutil.rmtree(TREE)
print(run(['java', '-jar', f'{WORK}/tools/apktool.jar', 'd', '-f',
           '-o', TREE, FS7])[-200:] or 'decoded')

# 2. patched libtogl
old = f'{TREE}/lib/arm64-v8a/libtogl.so'
new_bytes = open(TOGLESRC, 'rb').read()
fs7_bytes = zipfile.ZipFile(FS7).read('lib/arm64-v8a/libtogl.so')
assert len(new_bytes) == len(fs7_bytes), 'size drift'
# the patch writes an 88-byte region; up to all bytes may coincidentally
# match old content — assert the DIFFS are confined to [0x91610, 0x91668)
import sys as _s
_s.path.insert(0, '/home/z/my-project/scripts')
from elftool import Elf
e = Elf(fs7_bytes)
patch_off = e.vaddr_to_offset(0x91610)
inside = outside = 0
for i, (a, b) in enumerate(zip(fs7_bytes, new_bytes)):
    if a != b:
        if patch_off <= i < patch_off + 88:
            inside += 1
        else:
            outside += 1
print(f'libtogl: {inside} bytes changed, all inside patched region: {outside == 0}')
assert outside == 0 and inside >= 80
open(old, 'wb').write(new_bytes)
print('libtogl.so replaced with fs8 patch')

# 3. versions
mp = f'{TREE}/AndroidManifest.xml'
ms = open(mp).read()
anchor = '<manifest xmlns:android="http://schemas.android.com/apk/res/android"'
if 'android:versionCode' not in ms:
    ms = ms.replace(anchor, anchor +
                    f' android:versionCode="{VERSION_CODE}"'
                    f' android:versionName="{VERSION_NAME}"')
else:
    ms = re.sub(r'android:versionCode="\d+"', f'android:versionCode="{VERSION_CODE}"', ms)
    ms = re.sub(r'android:versionName="[^"]*"', f'android:versionName="{VERSION_NAME}"', ms)
open(mp, 'w').write(ms)
print(f'manifest -> {VERSION_CODE}/{VERSION_NAME}')

ymlp = f'{TREE}/apktool.yml'
yml = open(ymlp).read()
if 'versionInfo:' in yml:
    yml = re.sub(r'versionCode: \d+', f'versionCode: {VERSION_CODE}', yml)
    yml = re.sub(r"versionName: '?[^'\n]*'?", f"versionName: '{VERSION_NAME}'", yml)
else:
    yml += f"\nversionInfo:\n  versionCode: {VERSION_CODE}\n  versionName: '{VERSION_NAME}'\n"
open(ymlp, 'w').write(yml)
print(f'yml versionInfo -> {VERSION_CODE}/{VERSION_NAME}')

# 4. RuntimeAssets echo
ra = f'{TREE}/smali/com/sourceandroid/RuntimeAssets.smali'
s = open(ra).read()
old_echo = 'echo SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs7 code=17'
new_echo = f'echo SOURCE_ANDROID_APK flavor=portal2 version={VERSION_NAME} code={VERSION_CODE}'
assert s.count(old_echo) == 1
open(ra, 'w').write(s.replace(old_echo, new_echo))
print('RuntimeAssets echo -> fs8')

# cfg block sanity (must still be the fs7 block)
assert 'mat_bloom_scalefactor_scalar 0.6' in s
assert 'filterlightmaps' not in s
assert 'mat_hdr_level 0' in s

# 5. dex preservation
z7 = zipfile.ZipFile(FS7)
z1 = zipfile.ZipFile(f'{WORK}/fs1.apk')
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    h7 = z7.read(dex)
    h1 = z1.read(dex)
    assert h7 == h1, f'{dex} drifted in fs7!?'
    open(f'{TREE}/{dex}', 'wb').write(h1)
print('classes2-5.dex pinned to fs1 bytes at tree top level')

# 6. build
run(['java', '-jar', f'{WORK}/tools/apktool.jar', 'b', TREE,
     '-o', f'{WORK}/fs8-unsigned.apk'])
print('built fs8-unsigned.apk')
