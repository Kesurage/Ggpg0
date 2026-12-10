#!/usr/bin/env python3
"""Prepare an official-apktool build tree for the Portal 2 Android fullscreen/notch fix.

Input : /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src (custom apktool fork decode)
Output: /home/z/my-project/work/build-0.1.9-fs1  (official apktool 3.x layout)

Changes applied:
  1. res/values/styles.xml: GameTheme windowLayoutInDisplayCutoutMode never -> shortEdges
  2. Version bump: versionCode 10 -> 11, versionName 0.1.9 -> 0.1.9-fs1
  3. Layout conversion: stray root entries (kotlin/, META-INF/services/, .nomedia)
     moved under unknown/ with unknownFiles map entries so the official apktool
     restore step puts them back at their original APK paths.
Dex files are copied byte-identical (no smali roundtrip).
"""
import glob
import json
import os
import shutil

SRC = '/home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src'
BUILD = '/home/z/my-project/work/build-0.1.9-fs1'

VERSION_CODE = '11'
VERSION_NAME = '0.1.9-fs1'

# ---------------------------------------------------------------- fresh tree
if os.path.exists(BUILD):
    shutil.rmtree(BUILD)
os.makedirs(BUILD)

# ------------------------------------------------- standard apktool content
for item in ['AndroidManifest.xml', 'res', 'assets', 'lib', 'unknown']:
    src = os.path.join(SRC, item)
    dst = os.path.join(BUILD, item)
    if os.path.isdir(src):
        shutil.copytree(src, dst)
    else:
        shutil.copy2(src, dst)
    print('copied', item)

for dex in sorted(glob.glob(os.path.join(SRC, 'classes*.dex'))):
    shutil.copy2(dex, BUILD)
    print('copied', os.path.basename(dex))

# ---------------------------------- relocate stray root entries into unknown/
relocations = [
    (os.path.join(SRC, 'kotlin'), os.path.join(BUILD, 'unknown', 'kotlin'), 'kotlin/'),
    (os.path.join(SRC, 'META-INF', 'services'),
     os.path.join(BUILD, 'unknown', 'META-INF', 'services'), 'META-INF/services/'),
]
for src_dir, dst_dir, apk_prefix in relocations:
    shutil.copytree(src_dir, dst_dir)
    n = sum(len(files) for _, _, files in os.walk(dst_dir))
    print(f'relocated {n} files -> unknown/{apk_prefix}')

shutil.copy2(os.path.join(SRC, '.nomedia'), os.path.join(BUILD, 'unknown', '.nomedia'))
print('relocated .nomedia')

# ------------------------------------------------------------ styles fix
styles_path = os.path.join(BUILD, 'res', 'values', 'styles.xml')
with open(styles_path, encoding='utf-8') as f:
    styles = f.read()
old = '<item name="android:windowLayoutInDisplayCutoutMode">never</item>'
new = '<item name="android:windowLayoutInDisplayCutoutMode">shortEdges</item>'
assert old in styles, 'cutout mode item not found in styles.xml'
with open(styles_path, 'w', encoding='utf-8') as f:
    f.write(styles.replace(old, new))
print('patched styles.xml: GameTheme cutout mode never -> shortEdges')

# ------------------------------------------------------------- apktool.yml
with open(os.path.join(SRC, 'apktool.json')) as f:
    meta = json.load(f)

unknown_files = {k: str(v) for k, v in meta['unknownFiles'].items()}

# add relocated entries (APK path -> zip compression method, '8' = deflate)
for apk_dir, _, files in [
    ('kotlin', None, [os.path.basename(p) for p in
     glob.glob(os.path.join(BUILD, 'unknown', 'kotlin', '**', '*.kotlin_builtins'), recursive=True)]),
]:
    pass  # handled by the walk below

for rel_root, _, files in [
    ('kotlin', None,
     [os.path.relpath(p, os.path.join(BUILD, 'unknown', 'kotlin'))
      for p in glob.glob(os.path.join(BUILD, 'unknown', 'kotlin', '**', '*'), recursive=True)
      if os.path.isfile(p)]),
]:
    for rel in files:
        unknown_files[f'kotlin/{rel}'] = '8'

for p in glob.glob(os.path.join(BUILD, 'unknown', 'META-INF', 'services', '*')):
    unknown_files[f'META-INF/services/{os.path.basename(p)}'] = '8'
unknown_files['.nomedia'] = '8'

# sanity: every file on disk under unknown/ must have a map entry
disk_files = []
for root, _, files in os.walk(os.path.join(BUILD, 'unknown')):
    for fn in files:
        rel = os.path.relpath(os.path.join(root, fn), os.path.join(BUILD, 'unknown'))
        disk_files.append(rel.replace(os.sep, '/'))
missing_from_map = [f for f in disk_files if f not in unknown_files]
for f in missing_from_map:
    unknown_files[f] = '8'
    print(f'added missing unknown file to map: {f}')
missing_on_disk = [k for k in unknown_files if k not in disk_files]
if missing_on_disk:
    raise SystemExit(f'map entries without files on disk: {missing_on_disk}')
print(f'unknownFiles map: {len(unknown_files)} entries (disk: {len(disk_files)})')

lines = [
    '!!brut.androlib.meta.MetaInfo',
    'apkFileName: Portal_2_Android_v0.1.9_fs1.apk',
    'compressionType: false',
    'isFrameworkApk: false',
    'usesFramework:',
    '  ids:',
    '  - 1',
    "  tag: ''",
    'sdkInfo:',
    "  targetSdkVersion: '35'",
    "  minSdkVersion: '29'",
    'packageInfo:',
    "  forcedPackageId: '127'",
    '  renameManifestPackage: null',    'versionInfo:',
    f"  versionCode: {VERSION_CODE}",
    f"  versionName: '{VERSION_NAME}'",
    'sharedLibrary: false',
    'sparseResources: false',
    'compactEntries: false',
    'doNotCompress:',
]
lines += [f'- {x}' for x in meta['doNotCompress']]
lines.append('unknownFiles:')
lines += [f"  {k}: '{v}'" for k, v in sorted(unknown_files.items())]

with open(os.path.join(BUILD, 'apktool.yml'), 'w') as f:
    f.write('\n'.join(lines) + '\n')
print('wrote apktool.yml')

# ----------------------------------------------------------------- summary
total = sum(len(files) for _, _, files in os.walk(BUILD))
print(f'\nbuild tree ready: {BUILD} ({total} files)')
