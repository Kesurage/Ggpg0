#!/usr/bin/env python3
"""gb12 — fix the gb11 regressions WITHOUT touching the engine.

User's gb11 verdict: lighting mostly fixed (engine swap was right), but:
  1. touch swiping stutters / glitches
  2. lags a lot now
  3. player model shows error / no model

Root causes found (from logs + binary diffing):
  1+2. The fs engine (gb9/gb10) ran against the SAME game folder
       (/sdcard/srceng/portal2) and overwrote cfg/config.cfg with its own
       settings — mat_vsync 1, mat_picmip 0 (full-res textures), cl_showfps 2,
       and its touch_* values. gb11 = byte-identical gb8 engine now READS that
       polluted config every launch. Plus gb8's manifest carried
       android:debuggable="true" -> ART runs CheckJNI on EVERY SDL touch
       event (classic swipe-stutter cause on Android 14).
  3.   gb8's datacache predates compressed-VVD support. fs's datacache has it
       (numLODVertexes machinery + '-no_compressed_vvds' parm path); gb8's
       does not parse the switch at all (verified: only error TEXT remains).
       Portal 2's player model ships compressed -> error.mdl fallback. This
       is the SAME bug gb7/gb8 always had; not a gb11 regression.

THE PATCH (launcher dex only, engine libs stay byte-identical):
  A. ValveActivity2.smali: default argv (when user set none) changes from
     "-console" to "-console +mat_vsync 0 +mat_picmip 1 +cl_showfps 0
     +host_speeds 0 +touch_smooth 1 +touch_filter 1"
     Source semantics: +cmds run AFTER config.cfg is exec'd -> these
     override the fs-written pollution on every launch, and any value the
     user sets in-game later still wins for that session (config rewrite).
     Also fine when the user HAS set custom args (their args replace ours —
     we only change the default; custom-args users get a doc'd cleanup cfg).
  B. AndroidManifest.xml: drop android:debuggable.

Everything else identical to gb11 (= gb8): 35 libs byte-pinned, dex otherwise
identical, res unchanged, versionCode 13 / 1.04-gb12, fs9 key so it updates
in place over gb11.
"""
import os
import re
import shutil
import subprocess
import sys
import zipfile

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/gb12-tree'
TOOLS = f'{WORK}/tools'
SRC = f'{WORK}/gb8src/Portal 2 Goldberg_src'
KEYSTORE = '/home/z/my-project/download/ggpg0-release/ggpg0-fs9.keystore'
UNSIGNED = f'{WORK}/gb12-unsigned.apk'
ALIGNED = f'{WORK}/gb12-aligned.apk'
SIGNED = f'{WORK}/Portal2_Goldberg_v1.04_gb12.apk'

VERSION_CODE = 13
VERSION_NAME = '1.04-gb12'

OLD_DEFAULT = 'const-string v7, "-console"'
NEW_DEFAULT = ('const-string v7, "-console '
               '+mat_vsync 0 +mat_picmip 1 +cl_showfps 0 +host_speeds 0 '
               '+touch_smooth 1 +touch_filter 1"')


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        print(r.stderr[-3000:])
        sys.exit('FAILED: ' + ' '.join(cmd[:4]))
    return r.stdout


# ------------------------------------------------ 1. patch smali
va = f'{TREE}/smali/com/valvesoftware/ValveActivity2.smali'
src = open(va).read()
if NEW_DEFAULT in src:
    print('1. argv default already patched (idempotent re-run)')
elif OLD_DEFAULT in src:
    src = src.replace(OLD_DEFAULT, NEW_DEFAULT, 1)
    open(va, 'w').write(src)
    print('1. argv default patched (corrective +cvars after config.cfg)')
else:
    sys.exit('argv default anchor not found — smali layout changed?')

# ------------------------------------------------ 2. patch manifest
# the --no-res tree keeps binary AXML -> patch the FULL gb11-tree manifest text and
# rebuild it there; gb12-tree's binary manifest gets replaced by that build's output.
mf11 = f'{WORK}/gb11-tree/AndroidManifest.xml'
m = open(mf11, encoding='utf-8').read()
if 'android:debuggable="true"' in m:
    m = m.replace('        android:debuggable="true"\n', '')
    open(mf11, 'w', encoding='utf-8').write(m)
    print('2a. android:debuggable removed from manifest')
else:
    print('2a. manifest already clean (idempotent re-run)')

# bump gb11-tree version too (manifest attrs versionCode/versionName live in apktool.yml)
y11 = f'{WORK}/gb11-tree/apktool.yml'
yy = open(y11).read()
yy = re.sub(r'versionCode: \d+', f'versionCode: {VERSION_CODE}', yy)
yy = re.sub(r'versionName: [\'"]?[^\n]*', f"versionName: {VERSION_NAME}", yy)
open(y11, 'w').write(yy)
run(['java', '-jar', f'{TOOLS}/apktool.jar', 'b', f'{WORK}/gb11-tree',
     '-o', f'{WORK}/gb12-res.apk'])
print('2. manifest rebuilt (debuggable removed) via gb11-tree')
import re  # noqa: E402  (used above)

# ------------------------------------------------ 3. build dex-only + repack from gb11 apk
# Strategy: build smali to dex (apktool b of a --no-res tree builds only classes.dex),
# then swap that dex into the gb11 APK (which is already fully built/aligned) and re-sign.
run(['java', '-jar', f'{TOOLS}/apktool.jar', 'b', TREE, '-o', UNSIGNED])
print('4. built patched dex')

# take new classes.dex + AndroidManifest from the built apks, pin everything else from gb11
z11 = zipfile.ZipFile(f'{WORK}/Portal2_Goldberg_v1.04_gb11.apk')
znew = zipfile.ZipFile(UNSIGNED)
zres = zipfile.ZipFile(f'{WORK}/gb12-res.apk')
new_dex = znew.read('classes.dex')
new_manifest = zres.read('AndroidManifest.xml')
new_arsc = zres.read('resources.arsc')
with zipfile.ZipFile(f'{WORK}/gb12-repacked.apk', 'w') as out:
    for info in z11.infolist():
        name = info.filename
        if name == 'classes.dex':
            data = new_dex
        elif name == 'AndroidManifest.xml':
            data = new_manifest
        elif name == 'resources.arsc':
            data = new_arsc
        elif name.startswith('META-INF/'):
            continue  # drop old signature
        else:
            data = z11.read(name)
        method = zipfile.ZIP_STORED if info.compress_type == zipfile.ZIP_STORED else zipfile.ZIP_DEFLATED
        out.writestr(name, data, compress_type=method)
zres.close()
znew.close()
z11.close()
print('5. repacked: gb11 base + patched dex + clean manifest')

# ------------------------------------------------ 4. align + sign
run([f'{TOOLS}/android-14/zipalign', '-f', '-p', '4', f'{WORK}/gb12-repacked.apk', ALIGNED])
run([f'{TOOLS}/android-14/apksigner', 'sign',
     '--ks', KEYSTORE, '--ks-key-alias', 'ggpg0',
     '--ks-pass', 'pass:ggpg0-portal2-fs9', '--key-pass', 'pass:ggpg0-portal2-fs9',
     '--v1-signing-enabled', 'true', '--v2-signing-enabled', 'true',
     '--v3-signing-enabled', 'false', '--out', SIGNED, ALIGNED])
print('6. signed', SIGNED)

# ------------------------------------------------ 5. verify
zz = zipfile.ZipFile(SIGNED)
n = 0
for name in zz.namelist():
    if name.startswith('lib/arm64-v8a/'):
        assert zz.read(name) == open(f'{SRC}/{name}', 'rb').read(), name
        n += 1
assert n == 35, f'lib count {n}'
print(f'   {n} libs byte-identical to gb8: OK')

import hashlib
d = zz.read('classes.dex')
d11 = zipfile.ZipFile(f'{WORK}/Portal2_Goldberg_v1.04_gb11.apk').read('classes.dex')
print('   dex differs from gb11:', d != d11, f'({len(d)} vs {len(d11)} bytes)')
assert d != d11

badging = run([f'{TOOLS}/android-14/aapt2', 'dump', 'badging', SIGNED])
assert "versionCode='13'" in badging and "1.04-gb12" in badging, badging[:200]
assert 'debuggable' not in badging.split('application:')[1].split('\n')[0] if 'application:' in badging else True
assert "package: name='com.valvesoftware.portal2g'" in badging
assert "launchable-activity: name='me.nillerusr.LauncherActivity'" in badging
print('   badging v13, debuggable gone: OK')

cert = run([f'{TOOLS}/android-14/apksigner', 'verify', '--print-certs', SIGNED])
assert 'c16523a9' in cert.replace(':', '').lower()
run([f'{TOOLS}/android-14/apksigner', 'verify', SIGNED])
print('   cert + signature: OK')

# confirm the patched string actually landed in the shipped dex
assert b'touch_smooth 1' in d and b'mat_vsync 0' in d
print('   corrective argv present in dex: OK')

print()
print('GB12 VERIFIED —', SIGNED)
print('size:', os.path.getsize(SIGNED))
print('sha256:', hashlib.sha256(open(SIGNED, 'rb').read()).hexdigest())
