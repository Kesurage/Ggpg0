#!/usr/bin/env python3
"""Probe which convars actually exist in the shipped engine binaries.

Extracts lib/arm64/*.so from fs1.apk and greps printable strings for the
candidate convars fs6 might set. Evidence-first: nothing goes into the cfg
that the binaries don't know about. Also hunts shader-cache path hints.
"""
import zipfile

CANDIDATES = [
    # fps display
    'cl_showfps', 'cl_showfps2', 'net_graph',
    # threading / perf
    'mat_queue_mode', 'r_threaded_client_shadow_manager',
    'r_threaded_particles', 'r_threaded_renderables',
    'r_queued_rop_start', 'mat_vsync', 'fps_max',
    'snd_mix_async', 'mod_load_mesh_async', 'mod_load_vcollide_async',
    'mod_load_anims_async', 'host_thread_mode', 'mat_norendering',
    # texture / quality levers
    'mat_picmip', 'mat_trilinear', 'mat_filterlightmaps',
    'mat_forceaniso', 'mat_aniso_override', 'mat_mipmaptextures',
    'mat_reducefillrate', 'r_lod', 'r_pixelfog', 'mat_fastspecular',
    'mat_specular', 'mat_bumpmap', 'mat_phong',
    # shader cache
    'mat_autosave_glshaders', 'mat_autoload_glshaders', 'glshaders',
    'shadercache', 'shader_cache', 'ogl_shaders', 'shaderapigl',
    'mat_autosave', 'mat_autoload',
    # upscaling-ish (long shots, expect absent)
    'uberscan', 'r_screen', 'mat_scale', 'fsr', 'sgsr',
]

LIBS = ['libengine.so', 'libclient.so', 'libmaterialsystem.so',
        'libshaderapidx9.so', 'libtogl.so', 'libstudiorender.so',
        'libvgui2.so', 'libvguimatsurface.so', 'libserver.so',
        'libdatacache.so', 'libvstdlib.so', 'libtier0.so']

z = zipfile.ZipFile('/home/z/my-project/work/fs1.apk')
found = {c: [] for c in CANDIDATES}
for lib in LIBS:
    data = z.read('lib/arm64-v8a/' + lib)
    # printable-strings sweep (ASCII, >=4 chars)
    words = set()
    cur = []
    for b in data:
        if 32 <= b < 127:
            cur.append(chr(b))
        else:
            if len(cur) >= 4:
                words.add(''.join(cur))
            cur = []
    if len(cur) >= 4:
        words.add(''.join(cur))
    for c in CANDIDATES:
        if c in words:
            found[c].append(lib)

print('%-34s %s' % ('convar', 'found in'))
print('-' * 100)
for c in CANDIDATES:
    libs = found[c]
    mark = 'MISSING' if not libs else ','.join(l.replace('lib', '').replace('.so', '') for l in libs)
    print('%-34s %s' % (c, mark))
