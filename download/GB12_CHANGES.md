# gb12 — fixing the gb11 leftovers: lag, touch stutter, and the player-model verdict

gb11's engine was right (you said lighting is mostly back). The three things
you still felt all have real causes, found in your logs and the binaries:

## 1. "Lags a lot now" — the fs engine poisoned your config

gb9/gb10 (the fs engine) ran against the **same game folder** gb11 uses
(`/sdcard/srceng/portal2/`) and **overwrote `cfg/config.cfg`** with its own
settings (your Dec 14 log shows the writes). gb11's engine is byte-identical
to gb8's, but it now *reads* that file every launch, inheriting:

- `mat_vsync 1` — vsync forced on (input lag + halved framerate feel)
- `mat_picmip 0` — full-resolution textures (your Mali-G57 MC2 pays for that)
- `cl_showfps 2`, its touch-sensitivity values, its threading settings

**gb12 fix:** the launcher now passes corrective `+` commands
(`+mat_vsync 0 +mat_picmip 1 +cl_showfps 0 +host_speeds 0 +touch_smooth 1
+touch_filter 1`) which Source executes *after* loading config.cfg — so the
fs pollution is overridden on every launch, no manual cfg editing needed.
If you change a setting in the game's own options menu later, your choice
still applies (it writes config.cfg at exit; our defaults re-apply only the
listed ones). If you had typed your own launch arguments in the launcher,
those replace the defaults — tell me and I'll give you a one-time cfg to
clean up instead.

## 2. Touch stutter / glitchy swiping — the app was running in debug mode

gb8's manifest (carried into gb11) had `android:debuggable="true"`. On
Android 14 that makes ART run **CheckJNI on every JNI call** — and SDL
makes a JNI call per touch/motion event. That's the classic cause of
swipe stutter in SDL games on modern Androids.

**gb12 fix:** `debuggable` removed. Plus the touch smoothing cvars above
(`touch_smooth 1`, `touch_filter 1` — both exist in this engine's touch
system).

## 3. Player model = error — the honest verdict

This is **the same bug gb7/gb8 always had** (you told me originally: "only
thing broke was player model + mods"). I dug into the binaries to be sure:

- Your game data's player model (`chell/player.mdl`) ships with
  **compressed vertex data** (a VVD format feature).
- The gb8 engine's `datacache` **predates compressed-VVD support**: it
  can't decompress them, so the render gets no vertex data and falls back
  to `error.mdl` — exactly "shows an error, no player model".
- The fs engine (gb9/10) *has* the newer `datacache` with that support
  (I verified the difference in the binaries: `numLODVertexes` machinery +
  the `-no_compressed_vvds` code path). That's the one thing it did better.
- I checked porting it: the switch text in gb8's error message is a fossil
  — gb8's code never parses `-no_compressed_vvds` (I traced every
  `CommandLine()` call in datacache/studiorender: all are DLL-connect
  checks). Passing the switch does nothing. Porting the fs decompression
  machinery into the old binary is a multi-day binary-surgery project with
  real brick risk, and I won't ship speculative patches on your only
  working build.

**Realistic options for the model, in order of my recommendation:**
1. **Live with error.mdl in this build** (everything else works).
2. **Uncompressed player VVDs**: replace the game data's
   `models/player/chell/*.vvd` with uncompressed versions (re-compiled
   from the same model). If you can get me one of those .vvd files (or
   tell me your game data's exact source/deploy link), I can check its
   header and, if it's compressed, prepare exact de-compressed
   replacements you drop into the folder — no APK change needed.
3. **Binary-port the fs datacache support** — I'll do it only if you
   explicitly want to fund the risk; not recommended before option 2 is
   tried.

## What gb12 is (技术上)

- Engine: **byte-identical to gb8** — all 35 libs hash-verified again
- Launcher dex: one string changed (the default launch args above)
- Manifest: `debuggable` removed, `versionCode 13` / `1.04-gb12`
- Same signing key as gb9/10/11 → **installs as an in-place update over
  gb11**, nothing to uninstall, saves untouched

## Install

Update over gb11 directly. First launch: the corrective cvars apply
automatically. If it still stutters after a minute of play, open the
in-game console and type `cl_showfps 2` and tell me the three numbers it
shows — that pinpoints the remaining hot spot.

APK SHA-256: `d1b1c94225fd2d360c2d892cd360dc4fcccf23d617c0c331fb97d7f1ecbf5ba7`
