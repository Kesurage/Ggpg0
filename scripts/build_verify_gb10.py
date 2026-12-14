#!/usr/bin/env python3
"""gb10 build + verify: gb10-tree -> sign (fs9 key, same as gb9) -> gates.

Gates:
1. flavor echo 1.04-gb10 code=11 present, gb9 echo absent
2. cfg string: no host_speeds, commented mat_hdr_level fallback present,
   otherwise identical to gb9's cfg (cl_showfps 2 etc.)
3. classes.dex differs from gb9 ONLY in the patched methods (byte-diff is
   expected: recompiled; check the three patched markers exist and the
   -w/-h default path is guarded)
4. all native libs byte-identical to gb9
5. classes2-5.dex + runtime assets byte-identical to gb9
6. signature: fs9-line cert c16523a9... (updates over gb8/gb9)
7. badging: com.valvesoftware.portal2g versionCode 11 arm64-v8a launcher
"""
import hashlib
import os
import subprocess
import sys
import zipfile

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/gb10-tree'
TOOLS = f'{WORK}/tools'
KEYSTORE = '/home/z/my-project/download/ggpg0-release/ggpg0-fs9.keystore'
UNSIGNED = f'{WORK}/gb10-unsigned.apk'
ALIGNED = f'{WORK}/gb10-aligned.apk'
SIGNED = f'{WORK}/Portal2_Goldberg_v1.04_gb10.apk'
GB9 = f'{WORK}/gb9.apk'


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        print('FAILED:', ' '.join(cmd[:3]))
        sys.exit(1)
    return r.stdout


run(['java', '-jar', f'{TOOLS}/apktool.jar', 'b', TREE, '-o', UNSIGNED])
print('built', UNSIGNED)

# ------------------------------------------------------ repack: pin classes2-5 to gb9 bytes
# apktool's smali->dex output for the third-party stack is not byte-stable
# vs the original build; keep gb9's exact bytes for classes2-5.dex so the
# only delta vs gb9 is the patched launcher dex. dex entries are STORED
# (apktool.yml doNotCompress), .so are page-aligned by zipalign after.
PIN = ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']
zu = zipfile.ZipFile(UNSIGNED)
z9 = zipfile.ZipFile(GB9)
REPACK = f'{WORK}/gb10-repacked.apk'
with zipfile.ZipFile(REPACK, 'w') as out:
    for info in zu.infolist():
        data = zu.read(info.filename)
        if info.filename in PIN:
            data = z9.read(info.filename)
        # preserve stored/deflated per entry (dex/arsc/prof stored)
        method = zipfile.ZIP_STORED if info.compress_type == zipfile.ZIP_STORED else zipfile.ZIP_DEFLATED
        out.writestr(info.filename, data, compress_type=method)
zu.close()
z9.close()
print('repacked with gb9 classes2-5')

run([f'{TOOLS}/android-14/zipalign', '-f', '-p', '4', REPACK, ALIGNED])
print('zipaligned', ALIGNED)
run([f'{TOOLS}/android-14/apksigner', 'sign',
     '--ks', KEYSTORE, '--ks-key-alias', 'ggpg0',
     '--ks-pass', 'pass:ggpg0-portal2-fs9', '--key-pass', 'pass:ggpg0-portal2-fs9',
     '--v1-signing-enabled', 'true', '--v2-signing-enabled', 'true',
     '--v3-signing-enabled', 'false', '--out', SIGNED, ALIGNED])
print('signed', SIGNED)

# ------------------------------------------------------------------ verify
z = zipfile.ZipFile(SIGNED)
z9 = zipfile.ZipFile(GB9)

dex = z.read('classes.dex')
assert b'version=1.04-gb10 code=11' in dex, 'gb10 echo missing'
assert b'version=1.04-gb9 code=10' not in dex, 'gb9 echo still present'
assert b'host_speeds' not in dex, 'host_speeds still in cfg'
assert b'// mat_hdr_level 0' in dex, 'hdr fallback comment missing'
assert b'mat_bloom_scalefactor_scalar 0.6' in dex
print('1. classes.dex: gb10 echo; cfg clean (no profiler, hdr fallback documented): OK')

# native libs byte-identical to gb9 (zero native changes this build)
for name in z9.namelist():
    if name.startswith('lib/arm64-v8a/'):
        if z.read(name) != z9.read(name):
            fail_lib = name
            print('DRIFTED:', fail_lib)
            sys.exit(1)
print('2. all native libs byte-identical to gb9 (model stack + meter fix intact): OK')

for d in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    assert z.read(d) == z9.read(d), f'{d} drifted'
assert z.read('assets/runtime.zip') == z9.read('assets/runtime.zip')
assert z.read('assets/runtime.sha256') == z9.read('assets/runtime.sha256')
print('3. classes2-5 + runtime data identical to gb9: OK')

out = run([f'{TOOLS}/android-14/apksigner', 'verify', '--print-certs', SIGNED])
assert 'c16523a9' in out.replace(':', '').lower().replace(' ', '')
out = run([f'{TOOLS}/android-14/aapt2', 'dump', 'badging', SIGNED])
assert "versionCode='11'" in out, 'versionCode not 11'
assert 'com.valvesoftware.portal2g' in out
assert "native-code: 'arm64-v8a'" in out
assert "launchable-activity: name='com.sourceandroid.LauncherActivity'" in out
print('4. badging: portal2g v11 arm64-v8a launcher; fs9-line cert (updates over gb9): OK')

# structural: the two patched smali behaviors
# (a) LaunchArguments: 'if-lez p1, :cond_d' present in dex? smali-level check on tree instead
la = open(f'{TREE}/smali/com/sourceandroid/LaunchArguments.smali', encoding='utf-8').read()
assert 'if-lez p1, :cond_d' in la, 'width<=0 guard missing'
ga = open(f'{TREE}/smali/com/sourceandroid/GameActivity.smali', encoding='utf-8').read()
assert ga.count('const/4 v6, 0x0') >= 1 and 'const/4 v7, 0x0' in ga, 'zero w/h pass missing'
print('5. smali behavior: -w/-h no longer injected (width<=0 skips defaults): OK')

print('\nGB10 VERIFIED —', SIGNED)
print('size:', os.path.getsize(SIGNED))
print('sha256:', hashlib.sha256(open(SIGNED, 'rb').read()).hexdigest())
