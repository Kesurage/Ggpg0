#!/usr/bin/env python3
"""fs7 convar probe: verify lighting/perf convars exist in OUR ARM64 binaries.

Runs against the fs6 APK (same engine binaries fs1-fs6 all ship). Only
convars confirmed here go into the fs7 cfg. Usage: probe_fs7.py <apk-path>.
"""
import sys
import zipfile

apk = sys.argv[1] if len(sys.argv) > 1 else 'fs6.apk'
z = zipfile.ZipFile(apk)

CAND = ['mat_fullbright', 'mat_hdr_level', 'mat_hdr_manual_range', 'r_lightmap_',
        'mat_lightmap_', 'r_dynamic', 'r_dynamiclighting', 'r_occlusion',
        'mat_motion_blur', 'r_flex', 'r_eyes', 'mat_parallaxmap',
        'mat_filterlightmaps', 'mat_filtertextures', 'r_light_average',
        'r_shadows', 'r_shadowstaticproprendering', 'cl_smooth',
        'r_drawstaticprops', 'mat_fastpath', 'mat_fastnobump',
        'r_updaterefracttexture', 'r_waterforcereflectents',
        'r_waterdrawreflection', 'r_waterdrawrefraction', 'r_cheapwater',
        'r_cheapwaterstart', 'r_cheapwaterend', 'r_glint_procedural',
        'r_flashlightdepthtexture', 'r_shadowrendertotexture', 'mat_shadowstate',
        'mat_alphatest', 'mat_softwarelighting', 'r_3dsky', 'mat_skybox_',
        'r_farz', 'r_drawviewmodel', 'cl_drawflashlight', 'mat_drawwater',
        'mat_norendering', 'host_thread_mode', 'r_threaded_clientshadow',
        'mat_maxframelatency', 'mat_frame_sync', 'r_queued_decals',
        'r_decal_coverage', 'r_decal_cullsize', 'r_decal_overlap_count',
        'r_decaldrawable', 'cl_detaildist', 'cl_detailfade', 'r_decals',
        'r_drawmodeldecals', 'r_drawbatchdecals', 'cl_showfps', 'fps_max',
        'r_renderheight', 'r_renderwidth', 'mat_screen_size', 'r_screen_scale']

LIBS = ['libengine.so', 'libclient.so', 'libmaterialsystem.so',
        'libshaderapidx9.so', 'libstdshader_dx9.so', 'libstudiorender.so',
        'libserver.so', 'libdatacache.so']
words = {}
for lib in LIBS:
    d = z.read('lib/arm64-v8a/' + lib)
    cur, ws = [], set()
    for b in d:
        if 32 <= b < 127:
            cur.append(chr(b))
        else:
            if len(cur) >= 4:
                ws.add(''.join(cur))
            cur = []
    if len(cur) >= 4:
        ws.add(''.join(cur))
    words[lib] = ws

found = {}
for c in CAND:
    hits = [l.replace('lib', '').replace('.so', '') for l in LIBS if c in words[l]]
    found[c] = hits
    print('%-34s %s' % (c, ','.join(hits) if hits else 'MISSING'))
