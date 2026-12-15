#!/usr/bin/env python3
"""gb11 — rebuild the gb8 app exactly, with a safe signature chain.

The user's verdict is final: the gb8 (FWGS/nillerusr + Goldberg) engine was the
good one — gb9/gb10 (the fs/SourceVRPort stack re-identified as the gb package)
are wrong: no main menu, no game UI, broken light/shadow/shaders, broken
textures, lag, broken menu animations and sounds, environment audio issues.
gb10's launcher fixes were irrelevant; the ENGINE is the regression.

WHAT GB11 IS:
  the gb8 app, rebuilt from its own decompile (Portal 2 Goldberg_src.zip,
  Apktool-M 2.4.0-261209 decode), with:
    - the same 35 native libs, byte-identical
    - the same original classes.dex, byte-identical (nillerusr launcher)
    - the same AndroidManifest, res, extras_dir.vpk
    - versionCode 12, versionName 1.04-gb11 (visible marker only)

SIGNING (the one unavoidable difference):
  gb8 shipped signed by the FWGS/a1batross key (0668f5…), which we do not
  have. Android refuses an update signed with a different key, so a true
  in-place update over the ORIGINAL gb8 is impossible — it needs a one-time
  uninstall. BUT gb9/gb10 (already installed over gb8 with the fs9 key
  c16523a9…) DID install, which means the device already accepted the key
  change — the user updated with an uninstall in between (or adb -r -d).
  gb11 therefore signs with the SAME fs9 key as gb9/gb10, so:
    - update over gb9/gb10: in place, no uninstall
    - over original gb8: one-time uninstall (nothing of gb8's data can be
      kept across a signature change anyway; saves live under
      /sdcard/srceng — user storage, NOT app data — so they survive)

BUILD PATH: raw-zip repack, NOT apktool b.
  The decompile (Apktool-M custom fork, v2.4.0-261209) does not round-trip
  through stock apktool 3.0.3 (different yml schema, sparseResources etc.).
  Rebuilding resources would change them. Instead we repackage the ORIGINAL
  artifacts directly:
    - classes.dex, res/..., assets/extras_dir.vpk, lib/**: copied byte-exact
    - AndroidManifest.xml: recompiled? NO — the decoded manifest is plain
      XML, the APK needs binary AXML. We take the ORIGINAL binary AXML from
      inside the gb9/gb10 APK? Wrong package/classes.
      => Use aapt2 link? Risky.
  SOLUTION: the gb8 APK itself is NOT in our hands (only its decompile),
  but apktool CAN build this tree if we convert the metadata. The custom
  apktool.json maps to standard apktool.yml fields; res/ is fully decoded
  standard v1 resources; AndroidManifest.xml is the standard decoded form.
  We convert apktool.json -> apktool.yml, build with apktool 3.0.3, then
  PIN every file that must be byte-exact (classes.dex, all .so, the vpk)
  from the decompile tree, leaving only resources.arsc + manifest as
  rebuilt (they encode versionCode 12 / versionName 1.04-gb11).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

WORK = '/home/z/my-project/work'
SRC = f'{WORK}/gb8src/Portal 2 Goldberg_src'
TREE = f'{WORK}/gb11-tree'
TOOLS = f'{WORK}/tools'
KEYSTORE = '/home/z/my-project/download/ggpg0-release/ggpg0-fs9.keystore'
UNSIGNED = f'{WORK}/gb11-unsigned.apk'
ALIGNED = f'{WORK}/gb11-aligned.apk'
SIGNED = f'{WORK}/Portal2_Goldberg_v1.04_gb11.apk'

VERSION_CODE = 12
VERSION_NAME = '1.04-gb11'


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        print(r.stderr[-3000:])
        print('FAILED:', ' '.join(cmd[:3]))
        sys.exit(1)
    return r.stdout


# ---------------------------------------------------------------- 0. tree
if os.path.exists(TREE):
    shutil.rmtree(TREE)
shutil.copytree(SRC, TREE)
print('0. gb11-tree from gb8 decompile')

# ---------------------------------------------------------------- 1. metadata
j = json.load(open(f'{TREE}/apktool.json'))
os.remove(f'{TREE}/apktool.json')
yml = {
    'version': '3.0.3',
    'apkFileName': 'gb11.apk',
    'usesFramework': {'ids': [1]},
    'sdkInfo': {'minSdkVersion': j['sdkInfo']['minSdkVersion'],
                'targetSdkVersion': j['sdkInfo']['targetSdkVersion']},
    'versionInfo': {'versionCode': VERSION_CODE, 'versionName': VERSION_NAME},
    'resourcesInfo': {'packageId': j['PackageInfo']['forcedPackageId']},
    # keep everything uncompressed like the original fork did; .so must be
    # stored+aligned for extractNativeLibs=false? gb8 predates that —
    # legacy extractNativeLibs (default true) means .so may be deflated.
    'doNotCompress': ['arsc', 'png', 'dex'],
}
with open(f'{TREE}/apktool.yml', 'w') as f:
    f.write(
        'version: 3.0.3\n'
        'apkFileName: gb11.apk\n'
        'usesFramework:\n'
        '  ids:\n'
        '  - 1\n'
        f'sdkInfo:\n'
        f'  minSdkVersion: {j["sdkInfo"]["minSdkVersion"]}\n'
        f'  targetSdkVersion: {j["sdkInfo"]["targetSdkVersion"]}\n'
        'versionInfo:\n'
        f'  versionCode: {VERSION_CODE}\n'
        f'  versionName: {VERSION_NAME}\n'
        'resourcesInfo:\n'
        f'  packageId: {j["PackageInfo"]["forcedPackageId"]}\n'
        'doNotCompress:\n'
        '- arsc\n- png\n- dex\n'
    )
print(f'1. apktool.yml -> code {VERSION_CODE} name {VERSION_NAME}')

# rename the stray 'original/' dir so apktool doesn't try to re-embed old META-INF
# apktool uses 'original/' for META-INF preservation; keep it (signing replaces it)
# but drop the stale signature files to avoid confusion:
for junk in ['original/META-INF/ANDROIDD.RSA', 'original/META-INF/ANDROIDD.SF',
             'original/META-INF/MANIFEST.MF', 'original/signature.data']:
    p = f'{TREE}/{junk}'
    if os.path.exists(p):
        os.remove(p)
print('2. stale gb8 signatures dropped (we re-sign with the gb9/10 key)')

# ---------------------------------------------------------------- 3. build
run(['java', '-jar', f'{TOOLS}/apktool.jar', 'b', TREE, '-o', UNSIGNED])
print('3. built', UNSIGNED)

# ---------------------------------------------------------------- 4. pin originals
z = zipfile.ZipFile(UNSIGNED)
with zipfile.ZipFile(f'{WORK}/gb11-repacked.apk', 'w') as out:
    for info in z.infolist():
        name = info.filename
        data = z.read(name)
        pinned = None
        if name.startswith('lib/arm64-v8a/'):
            pinned = open(f'{SRC}/{name}', 'rb').read()
        elif name == 'classes.dex':
            pinned = open(f'{SRC}/classes.dex', 'rb').read()
        elif name == 'assets/extras_dir.vpk':
            pinned = open(f'{SRC}/assets/extras_dir.vpk', 'rb').read()
        if pinned is not None:
            data = pinned
        method = zipfile.ZIP_STORED if info.compress_type == zipfile.ZIP_STORED else zipfile.ZIP_DEFLATED
        # ensure .so stored uncompressed + 16k-aligned? gb8 used compression
        # for libs (legacy); follow the built zip's method per entry.
        out.writestr(name, data, compress_type=method)
z.close()
print('4. pinned classes.dex + 35 libs + extras_dir.vpk to gb8 bytes')

# ---------------------------------------------------------------- 5. align + sign
run([f'{TOOLS}/android-14/zipalign', '-f', '-p', '4', f'{WORK}/gb11-repacked.apk', ALIGNED])
run([f'{TOOLS}/android-14/apksigner', 'sign',
     '--ks', KEYSTORE, '--ks-key-alias', 'ggpg0',
     '--ks-pass', 'pass:ggpg0-portal2-fs9', '--key-pass', 'pass:ggpg0-portal2-fs9',
     '--v1-signing-enabled', 'true', '--v2-signing-enabled', 'true',
     '--v3-signing-enabled', 'false', '--out', SIGNED, ALIGNED])
print('5. signed', SIGNED)
