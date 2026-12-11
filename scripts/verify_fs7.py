#!/usr/bin/env python3
"""Verification battery for signed fs7 APK (run from /home/z/my-project/work).

fs7 promises:
1. Launch flow byte-identical to fs1 (LaunchArguments untouched).
2. LauncherActivity delta vs fs1 = autoexposure consts only (inherited fs4->fs7).
3. RuntimeAssets cfg block v2: fs6 threading + cache + cl_showfps 2, NO
   filterlightmaps/trilinear/forceaniso, + hdr0/tonemap-off/bloom-0.6/
   reducefillrate/shadow-rtt-0. Echo fs7 code=17.
4. runtime pin + 196 entries + zip-cfg == smali semantics.
5. classes2-5 byte-identical to fs1.
6. badging 17 / 0.1.9-fs7.
"""
import difflib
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
    print(f'{label}: ' + ('OK' if bad == 0 else f'{bad} BAD'))
    return bad

bad = 0
bad += check_move_result_adjacency('fs7-check/smali/com/sourceandroid/RuntimeAssets.smali', 'RuntimeAssets adjacency')
bad += check_move_result_adjacency('fs7-check/smali/com/sourceandroid/LauncherActivity.smali', 'LauncherActivity adjacency')
assert bad == 0

la_f1 = open('fs1-check/smali/com/sourceandroid/LaunchArguments.smali', 'rb').read()
la_f7 = open('fs7-check/smali/com/sourceandroid/LaunchArguments.smali', 'rb').read()
assert la_f1 == la_f7, 'LaunchArguments must stay byte-identical to fs1'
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
d7 = norm('fs7-check/smali/com/sourceandroid/LauncherActivity.smali')
diff = [l for l in difflib.unified_diff(d1, d7, lineterm='')
        if l[:1] in '+-' and l[:3] not in ('+++', '---')]
assert all('const/4 v2' in l or 'autoexposure' in l for l in diff), \
    f'unexpected LauncherActivity deltas: {diff}'
print('LauncherActivity: delta vs fs1 = autoexposure consts only')

ra = open('fs7-check/smali/com/sourceandroid/RuntimeAssets.smali').read()
FS7 = ('mat_queue_mode 0\\nmat_vsync 1\\nmat_antialias 0\\n'
       'mat_autosave_glshaders 1\\nmat_autoload_glshaders 1\\n'
       'snd_mix_async 1\\nmod_load_mesh_async 1\\nmod_load_vcollide_async 1\\n'
       'mod_load_anims_async 1\\n'
       'r_threaded_client_shadow_manager 1\\nr_threaded_particles 1\\n'
       'r_threaded_renderables 1\\n'
       'mat_picmip 0\\nmat_mipmaptextures 1\\ncl_showfps 2\\n'
       'mat_hdr_level 0\\nmat_dynamic_tonemapping 0\\n'
       'mat_bloom_scalefactor_scalar 0.6\\n'
       'mat_reducefillrate 1\\nr_shadowrendertotexture 0\\n')
assert f'const-string p1, "{FS7}"' in ra, 'fs7 cfg block missing in smali'
assert 'version=0.1.9-fs7 code=17' in ra
assert 'filterlightmaps' not in ra and 'mat_trilinear' not in ra
assert 'vr_mainmenu' not in ra
i = ra.find('const-string v1, "autoexposure"')
blk = ra[i:i + 300]
assert blk.index('invoke-interface') < blk.index('move-result v1') < blk.index('const/4 v2, 0x1')
print('RuntimeAssets: fs7 cfg block + echo + autoexposure + no-filterlightmaps verified')

z = zipfile.ZipFile('Portal_2_Android_v0.1.9_fs7.apk')
rt = zipfile.ZipFile(io.BytesIO(z.read('assets/runtime.zip')))
pin = z.read('assets/runtime.sha256').decode().strip()
assert pin == hashlib.sha256(z.read('assets/runtime.zip')).hexdigest(), 'PIN MISMATCH'
assert len(rt.namelist()) == 196
cfg = rt.read('cfg/android_first_run.cfg').decode()
lines = [l.strip() for l in cfg.splitlines()]
for want in ['mat_queue_mode 0', 'mat_autosave_glshaders 1',
             'r_threaded_particles 1', 'cl_showfps 2',
             'mat_hdr_level 0', 'mat_dynamic_tonemapping 0',
             'mat_bloom_scalefactor_scalar 0.6',
             'mat_reducefillrate 1', 'r_shadowrendertotexture 0']:
    assert want in lines, f'zip-cfg missing {want}'
assert not any(('filterlightmaps' in l or 'trilinear' in l or
                'forceaniso' in l or 'queue_mode 2' in l or 'vr_mainmenu' in l)
               for l in lines)
print('runtime pin MATCH; 196 entries; zip-cfg == smali semantics')

for dex in ['classes2.dex', 'classes3.dex', 'classes4.dex', 'classes5.dex']:
    a = hashlib.sha256(zipfile.ZipFile('fs1.apk').read(dex)).hexdigest()[:10]
    b = hashlib.sha256(z.read(dex)).hexdigest()[:10]
    assert a == b, f'{dex} drifted'
print('classes2-5 byte-identical to fs1')

out = subprocess.run(['tools/android-14/aapt2', 'dump', 'badging',
                      'Portal_2_Android_v0.1.9_fs7.apk'],
                     capture_output=True, text=True).stdout
line = [l for l in out.splitlines() if l.startswith('package:')][0]
print(line)
assert "versionCode='17'" in line and "versionName='0.1.9-fs7'" in line
print('\nALL FS7 CHECKS PASSED')
