# fs6 — v0.1.9-fs6 changes (FINAL: perf + texture quality + FPS counter)

Last build of the line. Base: fs5 tree (launch flow byte-identical to fs1,
fs4 perf hunks, autoexposure off, fs5 signing key). fs6 is a pure
cfg/manifest pass — zero new smali beyond string edits, launch flow
untouched.

## Evidence-first: convar probe

`scripts/probe_convars.py` sweeps printable strings of every shipped
`lib/arm64/*.so` to confirm each candidate convar actually exists before it
goes in the cfg (setting unknown convars just spams "unknown command" and
does nothing). Results (device: Infinix X6882, Mali-G57 MC2, from the
sibling log the user supplied — same engine family):

| convar | present in | verdict |
| --- | --- | --- |
| `cl_showfps` / `net_graph` | libclient.so | real — FPS counter |
| `r_threaded_client_shadow_manager` / `_particles` / `_renderables` | libclient.so | real — threading |
| `mat_autosave_glshaders` / `mat_autoload_glshaders` | libshaderapidx9.so | real — shader cache persist |
| `mat_trilinear` / `mat_forceaniso` / `mat_filterlightmaps` / `mat_picmip` / `mat_mipmaptextures` | engine/client/materialsystem | real — texture quality |
| `fsr` / `sgsr` / `r_screen` / `uberscan` | **nowhere** | no upscaler hook exists |

## What fs6 changes (both cfg surfaces, semantics identical)

`android_settings.cfg` (RuntimeAssets smali string, applied every launch)
and `cfg/android_first_run.cfg` (runtime.zip, first-run/fresh installs):

    mat_queue_mode 0            # unchanged: queue-2 corrupted materials on Mali
    mat_vsync 1                 # unchanged: flicker fix
    mat_antialias 0
    mat_autosave_glshaders 1     # unchanged: persist compiled GL shaders
    mat_autoload_glshaders 1     # unchanged: reload next launch
    snd_mix_async 1
    mod_load_mesh_async 1
    mod_load_vcollide_async 1
    mod_load_anims_async 1
    r_threaded_client_shadow_manager 1   # NEW: client threading back
    r_threaded_particles 1               # NEW (fs2-era set; the corruption
    r_threaded_renderables 1             #      was tied to queue_mode 2, which stays 0)
    mat_trilinear 1             # NEW: no mip-seam banding
    mat_forceaniso 2            # NEW: 2x AF, sharp at grazing angles
    mat_filterlightmaps 1        # NEW: no blocky lightmap gradients
    mat_picmip 0                # NEW: full-res textures
    mat_mipmaptextures 1        # NEW: mipmaps on, no shimmer
    cl_showfps 2                # NEW: smoothed FPS counter in the corner

Plus: flavor echo `version=0.1.9-fs6 code=16`; `versionCode 16` /
`versionName 0.1.9-fs6`.

## The "lag after fs5" explanation

fs5 required a fresh install (new signing key), which wiped the app-scoped
GL shader cache — first sessions recompile every shader (hitching) until the
cache repopulates; `mat_autoload_glshaders` makes it persist thereafter.
fs6 also restores the fs2-era client threading that fs5's cleanup dropped
(queue-mode stays single-threaded where the Mali corruption lives).

## versionCode gotcha (documented for posterity)

apktool 3.0.3 takes `versionCode`/`versionName` for the built manifest from
the **decoded manifest's own attributes**, not from `apktool.yml` — yml
edits are inert. fs6 writes the attributes into the `<manifest>` opening
tag directly (`patch_fs6.py`, step 3 note). Verified via
`aapt2 dump badging`: 16 / 0.1.9-fs6.

## FSR 1.2 / SGSR — evaluated, not possible as a patch

No upscaler hook exists anywhere in the binaries (probe table above).
Source 2011's GLES pipeline has no post-process upscale stage; adding FSR
1.2/SGSR means injecting an ESSL pass into `libtogl.so`'s present path —
native binary surgery, out of scope for a final build. Practical
alternative shipped in the release notes: `-w 1280 -h 720` launch args
(panel upscales; big frame-time win on Mali-G57).

## Verification (`scripts/verify_fs6.py`, run against the signed APK)

move-result adjacency (both patched classes); `LaunchArguments` byte
identity with fs1; LauncherActivity delta vs fs1 = autoexposure consts
only; RuntimeAssets cfg block + echo + autoexposure ordering; runtime pin
match; 196-entry identity; zip-cfg == smali semantics line-for-line;
classes2-5 byte-identical to fs1; badging 16/0.1.9-fs6; v1+v2 signatures
with the fs5 cert (`efc4f5…`) — **updates in place over fs5**, saves and
shader cache preserved.
