> **⚠️ RETRACTED — v0.1.9-fs3 shipped invalid bytecode (a `const` between
> `invoke` and its `move-result`) that crashes the launcher before the
> engine starts, plus 46 malformed placeholder VTFs. Do not build from
> `patch_fs3.py`. Use [FS4_CHANGES.md](FS4_CHANGES.md) /
> `scripts/patch_fs4.py`; fs4 implements everything this document
> intended. Kept for the record.**

# fs3 — v0.1.9-fs3 changes (menu fixed, flicker/black-spot fixes)

Basis: the engine.log captured on-device (Infinix X6882 / Hot 50 4G, Mali-G57
MC2) plus binary inspection of this fork's native libs. Patch pipeline:
`scripts/patch_fs3.py` (fs2 tree -> fs3).

NOTE: that log came from the OTHER Portal 2 app (`com.valvesoftware.portal2`,
nillerusr's port — both apps share `/sdcard/srceng`, so the log file they write
gets overwritten by whichever app ran last). Findings still apply: same engine
family, same GPU, same content. Our fork's own log lives at
`/sdcard/srceng/logs/` per-session too — grab ours next time for fork-specific
diagnosis.

## 1. Main menu — why fs2's menu was broken, and the fs3 fix

fs2 stopped force-loading a map at boot (correct) but left the port's own menu
system disabled (`vr_mainmenu 0`). The engine's own string table documents the
consequence: "LIVEFIX9: … the VR panel layer only exists between
LevelInitPostEntity and level shutdown, so with no level there is nothing to
paint the menu onto." A menu with no surface and no backdrop = the broken/black
menu seen on fs2.

fs3:
- `vr_mainmenu 1` — SourceVR's menu system on (its strings confirm it provides
  New Game / Continue / Save Game / Load `save/%s.sav` / chapter select — the
  "save option" from the Android source engine).
- `vr_mainmenu_backdrop sp_a1_intro1` — LIVEFIX9 loads the intro chamber as a
  live 3D menu backdrop, exactly the path the engine built for menu-first boots.
- Menu fonts are shipped in `vr_overlay/fonts/` (so panels paint text — the
  engine warns "panels will not paint text" if scheme fonts fail to resolve).

## 2. Black spots

Reverted fs2's `mat_queue_mode 2` -> `0` and dropped the `r_threaded_*`
experiments. Threaded material queues are a known corruption source on Mali
(the device log shows a Mali-G57 MC2), and the engine has a "MTR: begin-issued
wait timed out after 2000 ms — demoting to mat_queue_mode 0" path — i.e. queue
2 can also hard-freeze 2s per demotion. Single-threaded materials at queue 0 is
the proven fs1 baseline.

## 3. Flicker

Two independent causes fixed:
- `mat_vsync 1` restored (fs2's vsync-off tore/flickered on this panel).
- **Auto-exposure now defaults OFF** in both the generated `android_settings.cfg`
  and the launcher's "Auto-Exposure Correction" checkbox. Rationale from the
  device log: the GPU exposes `GL_EXT_occlusion_query_boolean`, and this
  engine's own convar help for `p2_android_autoexposure` says the histogram
  loop "will hunt" (pulsing brightness) when occlusion queries answer with a
  boolean instead of a sample count. Mali does exactly that.

## 4. Kept from fs2 (safe, no-corruption-risk wins)

`mat_autosave_glshaders` / `mat_autoload_glshaders` (persistent GL shader
cache — no recompile stutter on map load), `snd_mix_async 1`,
`mod_load_mesh/vcollide/anims_async 1` (async model loading — smoother level
loads, part of "loading screen smoothing").

## 5. Menu texture probes — 46 placeholders shipped

The device log showed the engine probing 46 console-edition UI textures at
menu boot that PC Steam content never had (`basemodui_*` per-language sheets,
`community_bg1`, `config`, `config_default`, `extras`, `challenge_maplist`,
`dlc1_endmovie`, `editoritems`, `demoheader`, several `game_sounds_*` …).
Each probe is a filesystem miss (slow on flash + they render as black boxes
when the UI does resolve them). fs3 ships tiny 16x16 RGBA8888 neutral-gray VTF
placeholders for all 46 inside `runtime.zip`, so the probes resolve instantly
and nothing renders as a black box. `runtime.sha256` +
`runtime-manifest.json` regenerated accordingly.

## 6. Repo reference-source mirror fixes (fs2 leftovers)

The fs2 commit's Java mirror had two stale spots, fixed in this commit:
- the `SOURCE_ANDROID_APK` echo line was never bumped (still `version=0.1.9
  code=10`),
- the perf block's last line was a bogus `mod_launch_anims_async placeholder`
  artifact of the fs2 string-replace (the shipped APK smali was correct; only
  this reference file was wrong).

## Install note

fs2 was signed with a key lost to a sandbox recycle; the fs1 key survived and
is the durable lineage from now on. Uninstall fs2, install fs3 (same signer
as fs1: cert SHA-256 `5a0f788a6b2dcf6f0eab9c803ce495377aad7be29b18dbc8726ab6d71cf214f9`).
Game content in `/sdcard/srceng` is untouched.
