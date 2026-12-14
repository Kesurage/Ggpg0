# gb9 — the player model, in the gb app

**What you asked for:** fix the gb (new) app so it shows the player model —
"the main issue is the renderer; we need a modified gl4es, or a shim, or a
translation-layer error fix."

**What the evidence showed first (it matters):** there is no gl4es, no shim,
no translation layer in *either* app. Both render straight onto your
Mali-G57 via Valve's ToGL (GLES 3.2) — your upload's own engine log proves it
(GL_RENDERER="Mali-G57 MC2", GL 3.2, in both apps). The renderer theory was
tested against the binaries; it is disproven.

**Where the model actually comes from:** the old app's engine carries a
tracked-body subsystem (`libvrxr` + `libopenxr_loader`, 220 exported symbols,
hard-linked into its `libengine`). Your device log from the old line shows
it resolving and drawing the model: `PORTALVR-BODY: 'player/chell/player.mdl'
resolved … two-bone arms … tracked-leg chains`. The gb app's engine has none
of this code — no PORTALVR strings, no vrxr linkage, the libs don't exist.
No argv, config, or patch can add code that isn't there.

## So what gb9 is

The complete, device-proven **fs13 stack re-identified as the gb app**:
the same 38 native libs (all byte-identical to fs13, including `libvrxr`,
`libopenxr_loader`, the float-lightmap renderer, the exposure fix, the
on-screen profiler) inside the gb package identity:

- package `com.valvesoftware.portal2g`, versionCode 10 (1.04-gb9)
- signed with the gb line's key (the same key that signed gb8) →
  **installs as an in-place update over gb8; app data is kept**
- provider authorities remapped so it can coexist with the old
  com.sourceandroid.portal2 app if you keep both

It is *not* a modified gb engine — that engine simply lacks the model code,
and its source isn't available to add it. It is the fs engine, wearing the
gb app's name. Since you already confirmed the model works on your device in
fs13, gb9 carries that same rendering path with zero native changes.

## Verified before shipping (structure; no device in this sandbox)

10/10 gates: gb-line certificate (c16523a9…) — so it updates over gb8;
badging `com.valvesoftware.portal2g` v10 arm64-v8a with launcher; 38 libs
byte-identical to fs13 with libvrxr + libopenxr_loader present; dex
class-set and classes2–5 byte-identical to fs13; runtime assets identical;
old package identity fully removed; dex warning set identical to the
device-proven fs13 build.

## Install

Update in place over gb8 (no uninstall; data kept). If you also keep the old
app installed, the two now coexist side by side — different packages.

## Test on device (this is what confirms it end-to-end)

1. Launch, load a save, look at the player model (arms/legs) — the thing
   this whole build exists for.
2. Grab the profiler numbers at a laggy spot (`host_speeds 2` is already on):
   `NN fps -- inp(...) sv(...) cl(...) render(...) snd(...) cl_dll(...)`.
   High `render` = GPU, high `cl_dll` = client code, high `sv` = server.
3. One or two screenshots of the blown-bright lighting spots.
4. Capture the log right after playing — before opening the store's
   Portal 2 (the two apps overwrite each other's log file).

## Known-open items (unchanged from fs13; these are data-gated, not code-gated)

- Lag in spots — needs the profiler numbers to target the real hot spot.
- Blown brights around lights/portals — the scene renders into an 8-bit
  target while lightmaps are float; the real fix (float scene target) is a
  bigger patch and needs your screenshots to aim it.
- 12 "unknown shader" log lines (debug shader names gone from this engine
  build) — cosmetic, log-only.
- No Goldberg-emu multiplayer layer in this build (that was gb's stack);
  this is the single-player + visuals line.

APK SHA-256: `de7aa54a0e32e27f42d30c607c4261293b3aa4a6245127ed2bc732aef332d6cf`
