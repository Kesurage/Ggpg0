#!/usr/bin/env python3
"""fs13 build + verify: instrumented fs13-tree -> sign (fs9 key) -> checks."""
import hashlib
import os
import subprocess
import sys
import zipfile

sys.path.insert(0, '/home/z/my-project/scripts')
from elfhelper import Elf

WORK = '/home/z/my-project/work'
TREE = f'{WORK}/fs13-tree'
TOOLS = f'{WORK}/tools'
KEYSTORE = '/home/z/my-project/download/ggpg0-release/ggpg0-fs9.keystore'
UNSIGNED = f'{WORK}/fs13-unsigned.apk'
ALIGNED = f'{WORK}/fs13-aligned.apk'
SIGNED = f'{WORK}/Portal_2_Android_v0.1.9_fs13.apk'
FS12 = f'{WORK}/Portal_2_Android_v0.1.9_fs12.apk'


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
run([f'{TOOLS}/android-14/zipalign', '-f', '-p', '4', UNSIGNED, ALIGNED])
print('zipaligned', ALIGNED)
run([f'{TOOLS}/android-14/apksigner', 'sign',
     '--ks', KEYSTORE, '--ks-key-alias', 'ggpg0',
     '--ks-pass', 'pass:ggpg0-portal2-fs9', '--key-pass', 'pass:ggpg0-portal2-fs9',
     '--v1-signing-enabled', 'true', '--v2-signing-enabled', 'true',
     '--v3-signing-enabled', 'false', '--out', SIGNED, ALIGNED])
print('signed', SIGNED)

# ------------------------------------------------------------------ verify
z = zipfile.ZipFile(SIGNED)
z12 = zipfile.ZipFile(FS12)

dex = z.read('classes.dex')
assert b'version=0.1.9-fs13 code=23' in dex, 'fs13 echo missing'
assert b'host_speeds 2' in dex, 'host_speeds missing from cfg'
assert b'mat_bloom_scalefactor_scalar 0.6' in dex
assert dex.count(b'host_speeds') == 1, 'cfg patched more than once'
print('1. classes.dex: fs13 echo + host_speeds 2 in cfg (exactly once): OK')

# every native lib byte-identical to fs12 (zero native changes this build)
for name in z12.namelist():
    if name.startswith('lib/arm64-v8a/'):
        assert z.read(name) == z12.read(name), f'{name} drifted vs fs12'
e = Elf(bytearray(z.read('lib/arm64-v8a/libclient.so')))
assert e.word(0x449e60) == 0x52800000 and e.word(0x449e64) == 0xD65F03C0
print('2. all native libs byte-identical to fs12; fs12 meter patch intact: OK')

for d in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    assert z.read(d) == z12.read(d), f'{d} drifted'
assert z.read('assets/runtime.zip') == z12.read('assets/runtime.zip')
assert z.read('assets/runtime.sha256') == z12.read('assets/runtime.sha256')
print('3. classes2-5 + runtime data identical to fs12: OK')

out = run([f'{TOOLS}/android-14/apksigner', 'verify', '--print-certs', SIGNED])
assert 'c16523a9' in out.replace(':', '').lower().replace(' ', '')
out = run([f'{TOOLS}/android-14/aapt2', 'dump', 'badging', SIGNED])
assert "versionCode='23'" in out and "versionName='0.1.9-fs13'" in out
print('4. badging 23/0.1.9-fs13; fs9 cert (in-place update over fs12): OK')

print('\nFS13 VERIFIED —', SIGNED)
print('size:', os.path.getsize(SIGNED))
print('sha256:', hashlib.sha256(open(SIGNED, 'rb').read()).hexdigest())
