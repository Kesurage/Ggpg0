#!/usr/bin/env python3
"""fs9 build: patched fs9-tree -> unsigned APK -> zipalign -> sign (NEW fs9 key).

The fs5 keystore was lost in the sandbox recycle, so fs9 introduces a new key
(kept in /home/z/work/keys/ggpg0-fs9.keystore, shipped as a release asset).
Android will require a one-time uninstall when coming from fs5-fs8; saves live
under /sdcard/srceng and survive. The GL shader cache also survives (it lives
in the same shared dir), so first-launch recompile stutter is avoided.
"""
import os
import subprocess
import sys

WORK = '/home/z/work'
TREE = f'{WORK}/fs9-tree'
TOOLS = f'{WORK}/tools'
KEYDIR = f'{WORK}/keys'
KEYSTORE = f'{KEYDIR}/ggpg0-fs9.keystore'
UNSIGNED = f'{WORK}/fs9-unsigned.apk'
ALIGNED = f'{WORK}/fs9-aligned.apk'
SIGNED = f'{WORK}/Portal_2_Android_v0.1.9_fs9.apk'


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        print(r.stderr[-3000:])
        print('BUILD FAILED:', ' '.join(cmd[:3]))
        sys.exit(1)
    return r.stdout


# 1. build
run(['java', '-jar', f'{TOOLS}/apktool.jar', 'b', TREE, '-o', UNSIGNED])
print('built', UNSIGNED)

# 2. zipalign (4-byte; -p for .so page alignment)
run([f'{TOOLS}/android-14/zipalign', '-f', '-p', '4', UNSIGNED, ALIGNED])
print('zipaligned', ALIGNED)

# 3. keystore (create once)
os.makedirs(KEYDIR, exist_ok=True)
if not os.path.exists(KEYSTORE):
    run(['keytool', '-genkeypair', '-v',
         '-keystore', KEYSTORE,
         '-alias', 'ggpg0',
         '-keyalg', 'RSA', '-keysize', '2048',
         '-sigalg', 'SHA384withRSA',
         '-validity', '10950',
         '-storepass', 'ggpg0-portal2-fs9',
         '-keypass', 'ggpg0-portal2-fs9',
         '-dname', 'CN=Ggpg0 Release, OU=Portal2-Android, O=Ggpg0, L=Internet, ST=Internet, C=XX'])
    print('created new keystore', KEYSTORE)

# 4. sign (v1+v2, no v3)
run([f'{TOOLS}/android-14/apksigner', 'sign',
     '--ks', KEYSTORE,
     '--ks-key-alias', 'ggpg0',
     '--ks-pass', 'pass:ggpg0-portal2-fs9',
     '--key-pass', 'pass:ggpg0-portal2-fs9',
     '--v1-signing-enabled', 'true',
     '--v2-signing-enabled', 'true',
     '--v3-signing-enabled', 'false',
     '--out', SIGNED,
     ALIGNED])
print('signed', SIGNED)

# 5. verify signatures + badging
out = run([f'{TOOLS}/android-14/apksigner', 'verify', '--verbose',
           '--min-sdk-version', '23', SIGNED])
print(out)
out = run([f'{TOOLS}/android-14/aapt2', 'dump', 'badging', SIGNED])
for line in out.splitlines():
    if line.startswith(('package:', 'sdkVersion', 'targetSdk', 'native-code')):
        print(line)

# 6. size + hash
import hashlib
h = hashlib.sha256(open(SIGNED, 'rb').read()).hexdigest()
print('size:', os.path.getsize(SIGNED))
print('sha256:', h)
