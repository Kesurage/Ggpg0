# fs13 — v0.1.9-fs13 (instrumentation build: on-screen frame profiler; find the remaining lag + lighting spots)

Base: fs12. **No native code changed** — every `.so` is byte-identical to fs12, so the
float lightmaps and the disabled exposure meter carry over exactly. versionCode 23 /
`0.1.9-fs13`, signed with the **fs9 key — updates in place over fs12, no uninstall.**

```
APK: Portal_2_Android_v0.1.9_fs13.apk
SHA-256: df65e69e9f4fa1c0c22efccd3a156e659bd894a5ab460d728bf99621fe30c671
```

## Where the investigation stands

fs12 did its job (dark shadows fixed, meter dead — the new log confirms zero exposure
lines). Two complaints remain, and this build is about getting the DATA to finish them:

1. **"Lighting issues still persistent."** From disassembly: fs11/12 render the scene
   into an **8-bit** framebuffer (this fork is missing Valve's upgrade-to-float step
   for the full-screen render target), while the lightmaps themselves are now 16-bit
   float. Values above 1.0 clip at the framebuffer — blown highlights around
   lights/portals. To fix it properly (make the scene target float like Valve's real
   float-HDR path) I need to know WHICH spots still look wrong to you: a screenshot
   of one or two bad areas is worth more than another blind patch.
2. **"And the lag."** I ruled out every per-frame suspect the binaries expose: the
   exposure meter (dead in fs12), lightmap re-uploads (once per map in your log),
   texture-budget churn (198 MiB of a 384 MiB budget — fine), glow occlusion queries
   (identical since fs9, which ran smoothly). What's left can't be separated by
   reading code — it has to be measured. So fs13 turns on the engine's own profiler.

## What fs13 changes (config only)

Appends `host_speeds 2` to the boot cfg. Every frame, the top of your screen shows
Source's built-in profiler readout:

```
NN fps -- inp(0.05) sv(1.72) cl(0.31) render(38.40) snd(0.41) cl_dll(0.93) exec(0.10) ents(312) ticks(1)
```

- `render(...)` high → the GPU/float-path is the cost (lightmap sampling, fill rate)
- `cl_dll(...)` high → client think/renderables (the fork's per-frame client code)
- `sv(...)` high → server simulation
- `exec(...)`/`cl(...)` high → frame scheduling / threading

Numbers in hand, the next build targets the actual hot spot instead of a guess.
Type `host_speeds 0` in the in-game console to turn it off; `cl_showfps 2` (already
present) keeps showing smoothed fps in the corner.

## What I need from you with the next log

1. Play a minute where it feels laggy, **read the profiler line**, and tell me the
   numbers (a photo of the screen works too).
2. One or two **screenshots of the spots where lighting still looks wrong**
   (bright areas? specific rooms? portal glow?).
3. Grab the log right after playing OUR app, before opening the store Portal 2.

## Verification

- classes.dex: fs13 echo; `host_speeds 2` present exactly once; cfg otherwise identical
- all native libs byte-identical to fs12; fs12 meter patch verified in decoded libclient
- classes2-5.dex + runtime.zip + pin identical to fs12
- badging 23/0.1.9-fs13; fs9 certificate (in-place update)
