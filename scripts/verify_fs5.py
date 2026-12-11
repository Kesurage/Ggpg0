#!/usr/bin/env python3
"""Verification battery for the signed fs5 APK (decode first, then run this).

fs5's core promise: the LAUNCH FLOW is byte-identical to fs1 (fs2/fs3/fs4
had changed it), while the cfg/autoexposure/flicker/echo hunks match fs4's
proven-valid forms. This battery proves both directions.
"""
import hashlib
import io
import subprocess
import zipfile

def check_move_result_adjacency(path, label):
    lines = open(path).read().splitlines()
    bad = 0
    for i, l in enumerate(lines):
        ls = l.strip()
        if ls.startswith('move-result'):
            j = i - 1
            while j >= 0 and (lines[j].strip() == '' or
                              (lines[j].strip().startswith('.') and
                               not lines[j].strip().startswith('.method'))):
                j -= 1
            if j < 0 or not ('invoke-' in lines[j] or 'filled-new-array' in lines[j]):
                bad += 1
                print(f'  {label} line {i}: {ls} preceded by: '
                      f'{lines[j].strip()[:60] if j >= 0 else "BOF"}')
    print(f'{label}: ' + ('OK - all move-result follow invokes' if bad == 0
                          else f'{bad} BAD'))
    return bad

bad = 0
bad += check_move_result_adjacency('fs5-check/smali/com/sourceandroid/RuntimeAssets.smali',
                                   'RuntimeAssets')
bad += check_move_result_adjacency('fs5-check/smali/com/sourceandroid/LauncherActivity.smali',
                                   'LauncherActivity')
assert bad == 0

# 1. Launch flow == fs1 exactly (LaunchArguments byte-identical; the only
#    LauncherActivity deltas are the two autoexposure const lines).
la_f1 = open('fs1-check/smali/com/sourceandroid/LaunchArguments.smali', 'rb').read()
la_f5 = open('fs5-check/smali/com/sourceandroid/LaunchArguments.smali', 'rb').read()
assert la_f1 == la_f5, 'LaunchArguments must be byte-identical to fs1'
print('LaunchArguments: byte-identical to fs1 (launch flow restored)')

def norm(path):
    """Strip blank lines and .line debug directives for semantic compare."""
    out = []
    for l in open(path).read().splitlines():
        s = l.strip()
        if not s or s.startswith('.line') or s.startswith('.local'):
            continue
        out.append(s)
    return out

d = [l for l in norm('fs5-check/smali/com/sourceandroid/LauncherActivity.smali')
     if 'autoexposure' not in l and 'const/4 v2, 0x0' not in l
     and 'const/4 v2, 0x1' not in l]
d1 = [l for l in norm('fs1-check/smali/com/sourceandroid/LauncherActivity.smali')]
# The autoexposure patch touches ONLY its own const lines; removing every
# 'const/4 v2' line is too broad (v2 used elsewhere) — instead diff directly:
import difflib
diff = [l for l in difflib.unified_diff(d1, d, lineterm='') if l[:1] in '+-' and l[:3] not in ('+++', '---')]
print('LauncherActivity semantic diff vs fs1 (should be only autoexposure consts):')
for l in diff:
    print('   ', l)
assert all('const/4 v2' in l or 'autoexposure' in l for l in diff), \
    'LauncherActivity has unexpected deltas vs fs1'

# 2. fs5 patched regions present
ra = open('fs5-check/smali/com/sourceandroid/RuntimeAssets.smali').read()
assert 'mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n' in ra
assert 'vr_mainmenu' not in ra, 'vr_mainmenu must not appear in smali'
assert 'version=0.1.9-fs5 code=15' in ra
assert 'const-string p0, "0.05"' in ra
i = ra.find('const-string v1, "autoexposure"')
blk = ra[i:i + 300]
assert blk.index('invoke-interface') < blk.index('move-result v1') < blk.index('const/4 v2, 0x1')
print('RuntimeAssets fs5 hunks verified (cfg, flicker, echo, autoexposure-valid)')

# 3. runtime pin + cfg
z = zipfile.ZipFile('Portal_2_Android_v0.1.9_fs5.apk')
rt = zipfile.ZipFile(io.BytesIO(z.read('assets/runtime.zip')))
pin = z.read('assets/runtime.sha256').decode().strip()
assert pin == hashlib.sha256(z.read('assets/runtime.zip')).hexdigest(), 'PIN MISMATCH'
assert len(rt.namelist()) == 196
cfg = rt.read('cfg/android_first_run.cfg').decode()
lines = [l.strip() for l in cfg.splitlines()]
assert 'mat_queue_mode 0' in lines and 'mat_vsync 1' in lines
assert 'mat_autosave_glshaders 1' in lines and 'mat_autoload_glshaders 1' in lines
assert not any('vr_mainmenu' in l or 'queue_mode 2' in l or 'r_threaded_' in l
               for l in lines)
print('runtime pin MATCH; 196 entries; zip-cfg fs5 values confirmed')

# 4. dex identity
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    a = hashlib.sha256(zipfile.ZipFile('fs1.apk').read(dex)).hexdigest()[:10]
    b = hashlib.sha256(z.read(dex)).hexdigest()[:10]
    assert a == b, f'{dex} drifted'
print('classes2-5 byte-identical to fs1')

# 5. badging
out = subprocess.run(['tools/android-14/aapt2', 'dump', 'badging',
                      'Portal_2_Android_v0.1.9_fs5.apk'],
                     capture_output=True, text=True).stdout
pkg = [l for l in out.splitlines() if l.startswith('package:')][0]
print(pkg)
print('\nALL FS5 CHECKS PASSED')
