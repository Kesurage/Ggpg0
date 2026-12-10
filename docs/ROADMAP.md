# Roadmap — from recovery to a better Portal 2 Android

Phase plan for the fork. "L" = launcher-layer work (Java, buildable now);
"E" = engine-layer work (needs the recode strategy in phase 2).

## Phase 0 — done (this commit)

- [x] Pulled the decompiled package from the ggpg0 release
- [x] Identified the app: `com.sourceandroid.portal2` v0.1.9, flat-Android
      Source engine port (SourceVRPort/source-engine-quest lineage)
- [x] Recovered all first-party Java (launcher + SDL glue), manifest, res, assets
- [x] Catalogued all 38 native libraries with roles, sizes, build IDs
- [x] Extracted and documented the runtime layer (cfg/materials/shaders/legal)
- [x] Identified the legal posture: Source SDK license; content stays user-supplied
- [x] Organized the fork base (this repository)

## Phase 1 — launcher rebuild (L)

Goal: a reproducible Gradle build producing an installable APK with the stock
engine libs, so every later change is testable.

1. Assemble `build.gradle` per `docs/REBUILD.md` §3; pin dependencies per §4.
2. Repair the jadx seams (notably `LaunchArguments.parse/build` bytecode dumps).
3. Round-trip check: rebuilt APK vs original (paths, staging, first-run).
4. Set up CI (GitHub Actions, arm64 emulator or run-only smoke: assemble + lint).
5. Re-enable `minifyEnabled` with rules (the original shipped minified — R8).

Milestone: `./gradlew assembleRelease` → installable APK, identical runtime
behavior to v0.1.9.

## Phase 2 — engine source recovery (E, the "recode")

Goal: reconstruct compilable engine source for the modules we need to change,
not the whole engine. Strategy, in order of cost:

1. **Symbol-diff against public lineage.** The libs are not stripped:
   `nm -D` / `readelf` on `libengine.so`/`libclient.so`/`libserver.so` yields
   thousands of C++ symbols. Match them against:
   - `nillerusr/source-engine` (2017 engine, has an Android branch; the
     `Kesurage/source-engine` fork's `sourcevr` branch is this lineage)
   - `mapbase-source/source-sdk-2013` (game-code base; banner found in libserver.so)
   - Valve's 2017-era SDK code shape for `engine/`, `game/` layout
   The SourceVRPort deltas (OpenXR renderer, SGSR2, paint interfaces,
   `C_OP_SourceVRPortal2RenderModels`, AAudio audio, Bink/FFmpeg video) are the
   parts absent from public repos; the runtime layer's provenance docs already
   describe their architecture and provenance (`legal/PORTAL2-BINK-FFMPEG-PROVENANCE.md`).
2. **Start with leaf modules.** Recover `libvtex_dll.so`-class-sized components
   first (small dependency surface), then studiorender/vphysics, then the
   materialsystem/ToGL bridge, then engine core.
3. **Aim at a linkage-compatible rebuild**, not a byte-identical one: as long
   as the module exports the same interface symbols, the prebuilt siblings keep
   working. `libtier0`/`libvstdlib` interfaces (Valve's module factory pattern)
   make per-module substitution natural.
4. **Lift-and-shift option**: base the fork on `nillerusr/source-engine`'s
   Android branch wholesale, re-apply SourceVRPort behaviors module by module
   (they are well-documented in the provenance docs), then diff behaviors
   against the stock libs as the oracle.

Milestone: fork replaces ≥1 engine module with self-built code and the game
still boots.

## Phase 3 — bug fixing (L+E, driven by real reports)

Priority classes observed in the recovery itself (verify against user reports):

- **L: Storage/import edge cases.** `Storage.recover*` journaling semantics,
  shared-root probing (`$MuMuShared` etc.) — likely first-run/permission bugs on
  real devices (MANAGE_EXTERNAL_STORAGE + SAF dual paths).
- **L: Steam downloader.** Resume robustness, CDN auth expiry mid-download,
  guard-loop handling in `SteamSession`.
- **L: Launch-arg parser.** The two hand-recovered methods deserve unit tests
  (quote handling, 1200B/96-word caps, profile gating).
- **E (via runtime cfg first):** touch layout/`touch_default.cfg` ergonomics,
  `mat_queue_mode 0`/`fps_max 60` defaults — many perf bugs may be cfg-level,
  not code-level. Cheap wins before touching natives.
- **E: renderer/perf.** SGSR2 knobs (runtime latched-feature strings show
  fail-soft design), GLES preflight errors on exotic drivers
  (`SGSR2: GLES preflight error 0x%x`), shader-cache mismatches
  (ANNIVERSARY_SHADER_OVERRIDE path).
- **E: movie playback.** FFmpeg/Bink path is original SourceVRPort code with
  its own audio bridge — inspect `legal/PORTAL2-BINK-FFMPEG-PROVENANCE.md`
  architecture notes before touching it.

## Phase 4 — the "remake a better one" phase

Candidates (decide after phase 1, keep scope honest):

- Multi-game support via the already-present `GameContentProfile` catalog
  (the gate is one constant: `BuildTarget.PORTAL2_ONLY`).
- Mod manager UX: the classes are there; workshop integration is partially wired.
- Vulkan/updated ToGL paths, per-device render presets, sensible default
  resolution (current: min(display, 720p) with even-number rounding).
- Controller-first UX (the SDL glue already carries full gamepad handling).

## Guardrails

- Never commit Valve retail content. AppID 620 files are downloaded by the user,
  to the user's storage, with the user's credentials. Keep it that way.
- Keep the `legal/` pins intact through repacks (`docs/REBUILD.md` §1).
- Keep APK signature-stable across releases once published (Android update rules).
- Token hygiene: the repo-scoped token used for this project's pushes must be
  revoked after the project wraps (it was pasted in chat — replace it with a
  fine-grained, least-privilege token for future sessions).
