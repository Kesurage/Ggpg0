#!/usr/bin/env python3
"""Verification battery for the signed fs4 APK (decode first, then run this)."""
import hashlib
import io
import subprocess
import zipfile

def check_move_result_adjacency(path, label):
    """FAIL if any move-result* is not immediately preceded by an invoke-*
    (allowing only blank lines / .line / other directive noise in between)."""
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
            # move-result may follow invoke-* AND filled-new-array (both are
            # invoke-style opcode formats); only those.
            if j < 0 or not ('invoke-' in lines[j] or 'filled-new-array' in lines[j]):
                bad += 1
                print(f'  {label} line {i}: {ls} preceded by: '
                      f'{lines[j].strip()[:60] if j >= 0 else "BOF"}')
    print(f'{label}: ' + ('OK - all move-result follow invokes' if bad == 0
                          else f'{bad} BAD'))
    return bad

bad = 0
bad += check_move_result_adjacency('fs4-check/smali/com/sourceandroid/RuntimeAssets.smali',
                                   'RuntimeAssets')
bad += check_move_result_adjacency('fs4-check/smali/com/sourceandroid/LauncherActivity.smali',
                                   'LauncherActivity')
assert bad == 0

# patched regions present + correct
ra = open('fs4-check/smali/com/sourceandroid/RuntimeAssets.smali').read()
assert 'vr_mainmenu 1\\nvr_mainmenu_backdrop sp_a1_intro1\\n"' in ra
assert 'mat_queue_mode 0\\nmat_vsync 1' in ra
assert 'version=0.1.9-fs4 code=14' in ra
la = open('fs4-check/smali/com/sourceandroid/LauncherActivity.smali').read()
i = la.find('const-string v8, "autoexposure"')
blk = la[i:i + 320]
assert 'const/4 v2, 0x0' in blk and 'move-result v8' in blk and 'const/4 v2, 0x1' in blk
i = ra.find('const-string v1, "autoexposure"')
blk = ra[i:i + 300]
assert blk.index('invoke-interface') < blk.index('move-result v1') < blk.index('const/4 v2, 0x1')
print('patched regions verified in signed fs4 dex')

# runtime assets + identity pin
z = zipfile.ZipFile('Portal_2_Android_v0.1.9_fs4.apk')
rt = zipfile.ZipFile(io.BytesIO(z.read('assets/runtime.zip')))
pin = z.read('assets/runtime.sha256').decode().strip()
digest = hashlib.sha256(z.read('assets/runtime.zip')).hexdigest()
assert pin == digest, 'PIN MISMATCH'
assert len(rt.namelist()) == 196, f'unexpected entry count {len(rt.namelist())}'
cfg = rt.read('cfg/android_first_run.cfg').decode()
lines = [l.strip() for l in cfg.splitlines()]
assert 'vr_mainmenu 1' in lines and 'vr_mainmenu_backdrop sp_a1_intro1' in lines
assert 'mat_queue_mode 0' in lines and 'mat_vsync 1' in lines
assert not any('queue_mode 2' in l or 'r_threaded_' in l for l in lines)
print('runtime pin MATCH; 196 entries; cfg fs4 values confirmed')

# dex identity for untouched classes
for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    a = hashlib.sha256(zipfile.ZipFile('Portal_2_Android_v0.1.9_fs1.apk').read(dex)).hexdigest()[:10]
    b = hashlib.sha256(z.read(dex)).hexdigest()[:10]
    assert a == b, f'{dex} drifted'
print('classes2-5 byte-identical to fs1')

# badging
out = subprocess.run(['tools/android-14/aapt2', 'dump', 'badging',
                      'Portal_2_Android_v0.1.9_fs4.apk'],
                     capture_output=True, text=True).stdout
pkg = [l for l in out.splitlines() if l.startswith('package:')][0]
print(pkg)
print('\nALL FS4 CHECKS PASSED')
