#!/usr/bin/env python3
"""fs11 build: patched fs11-tree -> unsigned -> zipalign -> sign (fs9 key)."""
import hashlib
import os
import subprocess
import sys

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs11-tree'
TOOLS = f'{WORK}/tools'
KEYSTORE = '/home/z/my-project/download/ggpg0-release/ggpg0-fs9.keystore'
UNSIGNED = f'{WORK}/fs11-unsigned.apk'
ALIGNED = f'{WORK}/fs11-aligned.apk'
SIGNED = f'{WORK}/Portal_2_Android_v0.1.9_fs11.apk'


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        print(r.stderr[-3000:])
        print('BUILD FAILED:', ' '.join(cmd[:3]))
        sys.exit(1)
    return r.stdout


run(['java', '-jar', f'{TOOLS}/apktool.jar', 'b', TREE, '-o', UNSIGNED])
print('built', UNSIGNED)

run([f'{TOOLS}/android-14/zipalign', '-f', '-p', '4', UNSIGNED, ALIGNED])
print('zipaligned', ALIGNED)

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

out = run([f'{TOOLS}/android-14/apksigner', 'verify', '--verbose', SIGNED])
print('\n'.join(out.splitlines()[:6]))
out = run([f'{TOOLS}/android-14/aapt2', 'dump', 'badging', SIGNED])
for line in out.splitlines():
    if line.startswith('package:'):
        print(line)
print('size:', os.path.getsize(SIGNED))
print('sha256:', hashlib.sha256(open(SIGNED, 'rb').read()).hexdigest())
