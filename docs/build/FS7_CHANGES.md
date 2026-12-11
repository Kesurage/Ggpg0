# fs7 — v0.1.9-fs7 changes (lighting + performance; P2ASW verdict)

Base: fs6 (all inherited: launch flow byte-identical to fs1, autoexposure
off, GL shader cache, client threading, cl_showfps 2, fs5 signing key).
fs7 is again a cfg-only pass — classes2-5 stay byte-identical to fs1
(top-level dex preservation, see "Build notes").

## The P2ASW merge request — honest verdict

[EpicSentry/P2ASW](https://github.com/EpicSentry/P2ASW) was cloned and
audited in full (792 MB checkout):

- Windows x86 Source SDK project (VS2013 `game.sln`, `creategameprojects.bat`)
- `src/materialsystem/shaderapidx9/` contains **only** `locald3dtypes.h` —
  no GL translation layer; stdshaders are fxc-compiled HLSL
- Zero Android/ARM64/GLES/SDL code (`grep -rli android src/` → 1 hit, a
  false positive inside `vpc.exe` binary); no releases, no tags, no
  compiled binaries anywhere in the org
- "P2ASW is not a game, it is an SDK" — you must compile Windows DLLs

Our APK ships a prebuilt ARM64 GLES engine (leaked `source-engine-fportal2`
NDK-r10e lineage per its own log banner). P2ASW code cannot be linked,
loaded or run inside it. A literal merge would brick the APK.

**What merged instead — portable data:** P2ASW's `modsettings.cfg` tunes
Portal's bloom (`mat_bloom_scalefactor_scalar .6`) to fix over-bright,
washed lighting in the ASW engine. Verified present in our `libclient.so`,
carried into fs7. That is the honest extent of a binary-level merge.

## The lighting root cause (evidence chain)

- fs1 (user-confirmed good) cfg was **4 lines**: queue 0, vr_mainmenu 0,
  antialias 0, vsync 1.
- fs6 had grown to 18 lines. Among the additions: `mat_filterlightmaps 1`,
  `mat_trilinear 1`, `mat_forceaniso 2`.
- Probe of our shipped binaries (`scripts/probe_fs7.py`): **no**
  `r_lightmap_*` / `mat_lightmap_*` convars exist — the GLES port has no
  dedicated lightmap path to configure.
- On such ports, linear-filtering a *compressed lightmap atlas* bleeds texels
  across page boundaries: glowing seams, mis-tinted patches, shimmering
  static lighting — the reported symptoms. fs1 never set these and looked
  right.

**fs7 removes all three** (`mat_filterlightmaps`, `mat_trilinear`,
`mat_forceaniso`). Texture sharpness keeps `mat_picmip 0` +
`mat_mipmaptextures 1`, which fs1 also did not set but are risk-free
(resolution/mip flags, not sampling overrides).

## fs7 cfg v2 (both surfaces: RuntimeAssets string + runtime.zip entry)

    mat_queue_mode 0              # Mali queue-2 corruption guard (unchanged)
    mat_vsync 1
    mat_antialias 0
    mat_autosave_glshaders 1      # shader cache persist (unchanged)
    mat_autoload_glshaders 1
    snd_mix_async 1
    mod_load_mesh_async 1
    mod_load_vcollide_async 1
    mod_load_anims_async 1
    r_threaded_client_shadow_manager 1   # fs6 threading (unchanged)
    r_threaded_particles 1
    r_threaded_renderables 1
    mat_picmip 0                  # full-res textures (unchanged)
    mat_mipmaptextures 1
    cl_showfps 2                  # user-requested counter (unchanged)
    mat_hdr_level 0               # NEW: pin LDR (GLES port has no HDR fb)
    mat_dynamic_tonemapping 0     # NEW: no brightness pumping
    mat_bloom_scalefactor_scalar 0.6    # NEW: P2ASW bloom tuning
    mat_reducefillrate 1          # NEW: cheaper fill on Mali-G57
    r_shadowrendertotexture 0     # NEW: drop per-light shadow RTT pass
    # REMOVED vs fs6: mat_filterlightmaps, mat_trilinear, mat_forceaniso

All new cvars probed in the shipped `.so` files before writing (see
`scripts/probe_fs7.py` output table in the release notes).

## Build notes (dex preservation)

fs1–fs6 kept `classes2-5.dex` **byte-identical to fs1** because their trees
carried the original dex at the tree top level — apktool `b` reuses those
instead of re-smali-ing `smali_classes2..5`. A fresh full decode of fs6
(the fs7 starting point) lost that, and the first fs7 build recompiled all
dex (hash drift, real risk of instruction-order regressions in untouched
code). Fix: extract fs1's classes2-5.dex into `fs7-tree/` before build
(classes.dex must be rebuilt — it contains the patched RuntimeAssets).
`verify_fs7.py` asserts byte identity for classes2-5.

Also: apktool 3.0.3 reads versionCode/Name from the decoded *manifest
attributes* at build; `apktool.yml` `versionInfo` alone is inert (fs6
lesson, re-confirmed). fs7 sets both; badging verified 17/0.1.9-fs7.

## The log problem — solved for next time

Every "Send logs" so far captured the **official store Portal 2's**
`engine.log`: both apps use `/sdcard/srceng/` (Storage.sharedRoot falls
back to `srceng`), and LogBundle collects `engine.log` from the shared
game dir — so whichever app ran last wins. fs7's release notes ask the
user to grab `/sdcard/srceng/engine.log` right after a session of ours
(before launching the sibling).

## Verification (`scripts/verify_fs7.py`, against the signed APK)

move-result adjacency (both patched classes); LaunchArguments byte
identity with fs1; LauncherActivity delta vs fs1 = autoexposure consts
only; RuntimeAssets fs7 cfg block + echo + no-filterlightmaps; runtime pin
match; 196-entry identity; zip-cfg == smali semantics; classes2-5
byte-identical to fs1; badging 17/0.1.9-fs7; v1+v2 signatures, cert
`efc4f5…` — **updates in place over fs6**.
