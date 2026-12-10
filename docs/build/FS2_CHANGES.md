# fs2 — v0.1.9-fs2 changes (menu boot + performance pass)

Build: same resource+smali pipeline as fs1 (see [BUILDING.md](BUILDING.md)), plus
a smali patch stage. classes.dex is re-assembled from edited smali; classes2-5
remain the original bytes. Full patch set in `scripts/patch_fs2.py`.

## 1. Main menu boot (the launcher no longer skips the menu)

Original behavior: `LaunchArguments.build()` appended `+map <default>` for **every**
action that wasn't map/workshop/load/connect — including plain "Play" (`continue`),
"New game" (`new`), and a null action. The game jumped straight into `sp_a1_intro1`
(or the latest save via the continue→load remap in `lambda$launch$18`).

fs2 behavior:
- Only `host` (co-op listen server) still injects a default map (`mp_coop_start`).
- Everything else boots to the **Portal 2 main menu**. From the menu:
  Continue, New Game (chapter select), Load/Save, Options, and extras work
  natively — that's why the launcher's duplicate Save/Load dialogs are no longer
  needed for everyday play.
- User launch-args (`+map ...`, `+load ...`) in the launcher's launch-args box
  still work unchanged.
- The launcher's Save/Load browser items remain functional (they still call
  `launch("load", ...)`), but the normal flow is menu-first now.

## 2. Performance profile (target: Infinix Hot 50 4G, Helio G50)

The launcher regenerates `cfg/android_settings.cfg` on every game start. fs1
wrote `mat_queue_mode 0` there, forcing a **single-threaded material system** —
the engine's own log line says "Android allows only 0 or 2", and 0 rejects MTR.
fs2 writes:

    mat_queue_mode 2                  # threaded material system
    mat_vsync 0                       # vsync off — lower latency, fewer drops
    mat_antialias 0
    mat_autosave_glshaders 1         # persist compiled GL shaders
    mat_autoload_glshaders 1         # reload them next launch: no recompile stutter
    r_threaded_client_shadow_manager 1
    r_threaded_particles 1
    r_threaded_renderables 1
    snd_mix_async 1
    mod_load_mesh_async 1            # async model load -> smoother level loads
    mod_load_vcollide_async 1
    mod_load_anims_async 1
    vr_mainmenu 0

The same block was mirrored into `cfg/android_first_run.cfg` inside
`assets/runtime.zip` (first-run config for fresh installs), and
`assets/runtime.sha256` + `assets/runtime-manifest.json` were regenerated to
match (RuntimeAssets verifies the zip hash at startup and re-extracts when it
changes — this is also what makes the new cfg reach existing installs).

## 3. Flicker

- `vr_portal2_light_flicker` default softened from `0.25` to `0.05` (SourceVR's
  own convar that dims flickering fluorescent lights through the pattern instead
  of switching them fully off; 0 holds steady). The launcher's
  "reduce light flicker" checkbox still overrides this (1 = retail behavior).
- `mat_vsync 0` also removes vsync-induced tearing/flicker on puncin… on devices
  where the panel doesn't like 60 Hz lockstep.
- Shader-cache persistence removes the "shader recompile flash" on map load.

## 4. Shaders / textures (part 1 — safe, verified fixes)

- The shipped `runtime.zip` shaders/fxc/*.vcs files (96 dynamic combos, v6) are
  already correct for this engine and are mounted via `EXTRAS_VPK_PATH` ahead of
  game VPKs. If your game content came from a recent Steam download (2024
  anniversary build), its VPK shaders are incompatible — the overlay protects
  the hl2-family shaders. For a definitive fix we need your engine.log (see
  "What fs2 cannot fix without a log" below).
- `mat_autoload_glshaders 1` loads the persisted shader cache at boot instead
  of compiling cold every launch.

## What fs2 cannot fix without a log

Uploaded engine.log did not arrive in this session. For the remaining issues
(screen flicker instances, "shader broken" textures, remaining lag spikes),
please grab a log:

- In the launcher, tap the **"Send logs" / share button** after a session with
  the issues. It shares a zip (LogShareProvider).
- Or pull: `adb pull /storage/emulated/0/srceng/logs/` (or wherever your content
  root's `logs/` folder is).

Things the log will pin down: whether the anniversary-shader mismatch fires,
which shader combos fail (GLMSHADERREFUSE lines), mat_queue_mode demotion events
("MTR: begin-issued wait timed out -- demoting to mat_queue_mode 0"), autoexposure
hunting loops, and load-time hot spots.
