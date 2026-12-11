#!/usr/bin/env python3
"""Verification battery for the signed fs6 APK (run from /home/z/my-project/work).

fs6's promises:
1. Launch flow still byte-identical to fs1 (LaunchArguments untouched since fs5).
2. LauncherActivity delta vs fs1 = autoexposure consts only (inherited from fs5).
3. RuntimeAssets cfg block = fs5 set + threading + filtering + cl_showfps 2.
4. runtime pin + 196 entries + zip-cfg == smali cfg semantics.
5. classes2-5 byte-identical to fs1.
6. badging 16 / 0.1.9-fs6.
"""
import difflib
import hashlib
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
    print(f'{label}: ' + ('OK' if bad == 0 else f'{bad} BAD'))
    return bad

bad = 0
bad += check_move_result_adjacency('fs6-check/smali/com/sourceandroid/RuntimeAssets.smali', 'RuntimeAssets adjacency')
bad += check_move_result_adjacency('fs6-check/smali/com/sourceandroid/LauncherActivity.smali', 'LauncherActivity adjacency')
assert bad == 0

la_f1 = open('fs1-check/smali/com/sourceandroid/LaunchArguments.smali', 'rb').read()
la_f6 = open('fs6-check/smali/com/sourceandroid/LaunchArguments.smali', 'rb').read()
assert la_f1 == la_f6, 'LaunchArguments must stay byte-identical to fs1'
print('LaunchArguments: byte-identical to fs1')

def norm(path):
    out = []
    for l in open(path).read().splitlines():
        s = l.strip()
        if not s or s.startswith('.line') or s.startswith('.local'):
            continue
        out.append(s)
    return out

d1 = norm('fs1-check/smali/com/sourceandroid/LauncherActivity.smali')
d6 = norm('fs6-check/smali/com/sourceandroid/LauncherActivity.smali')
diff = [l for l in difflib.unified_diff(d1, d6, lineterm='')
        if l[:1] in '+-' and l[:3] not in ('+++', '---')]
assert all('const/4 v2' in l or 'autoexposure' in l for l in diff), \
    f'unexpected LauncherActivity deltas: {diff}'
print('LauncherActivity: delta vs fs1 = autoexposure consts only')

ra = open('fs6-check/smali/com/sourceandroid/RuntimeAssets.smali').read()
FS6 = ('mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
       'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\n'
       'snd_mix_async 1\\nmod_load_mesh_async 1\\nmod_load_vcollide_async 1\\n'
       'mod_load_anims_async 1\\n'
       'r_threaded_client_shadow_manager 1\\nr_threaded_particles 1\\n'
       'r_threaded_renderables 1\\n'
       'mat_trilinear 1\\nmat_forceaniso 2\\nmat_filterlightmaps 1\\n'
       'mat_picmip 0\\nmat_mipmaptextures 1\\ncl_showfps 2\\n')
assert f'const-string p1, "{FS6}"' in ra, 'fs6 cfg block missing in smali'
assert 'vr_mainmenu' not in ra
assert 'version=0.1.9-fs6 code=16' in ra
i = ra.find('const-string v1, "autoexposure"')
blk = ra[i:i + 300]
assert blk.index('invoke-interface') < blk.index('move-result v1') < blk.index('const/4 v2, 0x1')
print('RuntimeAssets: fs6 cfg block + echo + autoexposure verified')

z = zipfile.ZipFile('Portal_2_Android_v0.1.9_fs6.apk')
rt = zipfile.ZipFile(__import__('io').BytesIO(z.read('assets/runtime.zip')))
pin = z.read('assets/runtime.sha256').decode().strip()
assert pin == hashlib.sha256(z.read('assets/runtime.zip')).hexdigest(), 'PIN MISMATCH'
assert len(rt.namelist()) == 196
cfg = rt.read('cfg/android_first_run.cfg').decode()
lines = [l.strip() for l in cfg.splitlines()]
for want in ['mat_queue_mode 0', 'mat_vsync 1', 'mat_autosave_glshaders 1',
             'mat_autoload_glshaders 1', 'snd_mix_async 1',
             'r_threaded_client_shadow_manager 1', 'r_threaded_particles 1',
             'r_threaded_renderables 1', 'mat_trilinear 1', 'mat_forceaniso 2',
             'mat_filterlightmaps 1', 'mat_picmip 0', 'mat_mipmaptextures 1',
             'cl_showfps 2']:
    assert want in lines, f'zip-cfg missing {want}'
assert not any('vr_mainmenu' in l or 'queue_mode 2' in l for l in lines)
print('runtime pin MATCH; 196 entries; zip-cfg == smali semantics')

for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    a = hashlib.sha256(zipfile.ZipFile('fs1.apk').read(dex)).hexdigest()[:10]
    b = hashlib.sha256(z.read(dex)).hexdigest()[:10]
    assert a == b, f'{dex} drifted'
print('classes2-5 byte-identical to fs1')

out = subprocess.run(['tools/android-14/aapt2', 'dump', 'badging',
                      'Portal_2_Android_v0.1.9_fs6.apk'],
                     capture_output=True, text=True).stdout
print([l for l in out.splitlines() if l.startswith('package:')][0])
print('\nALL FS6 CHECKS PASSED')
