# Architecture — Portal 2 Android (ggpg0)

This document maps how the recovered pieces fit together at runtime. File names refer to
this repository's layout. Everything below was established from the decompiled launcher
code, the manifest, and the native binaries themselves.

## Bird's-eye view

```
┌──────────────────────────────────────────────────────────────────────┐
│ Android app (com.sourceandroid.portal2)                              │
│                                                                      │
│  LauncherActivity (UI: status, tools, Steam login, import, mods)      │
│        │                                                             │
│        ├── ImportService / CopyImporter / MoveImporter               │
│        ├── SteamDownloadActivity + SteamDownloadService              │
│        │       └── SteamSession/SteamDownloads/SteamTransfer         │
│        │           (JavaSteam: logon, depot + manifest fetch, CDN     │
│        │            download of AppID 620 content, VPK validation)   │
│        ├── ModManager / ModManagerActivity / GameMod                 │
│        └── launch → GameActivity                                     │
│                    │                                                 │
│                    ├── RuntimeAssets.prepare()  ── unpack runtime.zip │
│                    │   (SHA-256-pinned, idempotent, atomic)          │
│                    ├── Storage.lock/recover/ready() ── content state  │
│                    ├── LaunchArguments.build() ── engine cmdline      │
│                    └── SDL2 activity: load SDL2 + launcher libs,      │
│                        call LauncherMainAndroid(args)                │
└────────────────────────────┬─────────────────────────────────────────┘
                             │ JNI / env vars
┌────────────────────────────▼─────────────────────────────────────────┐
│ Native Source engine (prebuilt .so, 38 libs)                          │
│  liblauncher.so → libengine.so → libclient/libserver (portal2 game)  │
│  libvrxr.so (OpenXR/VR path + SGSR2) · libtogl + shaderapidx9 (GLES)  │
│  audio: AAudio · vaudio_opus/minimp3 · libphonon · video_bink(FFmpeg)│
│  content: filesystem_stdio, datacache, scenefilecache, vtex_dll,     │
│           studiorender, vphysics, vgui2/vguimatsurface, GameUI        │
└────────────────────────────┬─────────────────────────────────────────┘
                             │
              /sdcard/srceng/ (shared root) and app-external storage
              runtime/  staged runtime layer (shaders, cfg, materials)
              content/  Steam AppID 620 depot folders (user-supplied)
              user/     writable game data per profile (saves, cfg)
```

## The launch sequence (recovered from GameActivity.onCreate)

1. Resolve `GameContentProfile` (this build: `PORTAL2` only — `BuildTarget.PORTAL2_ONLY`).
2. Acquire `Storage.lock()` (file lock, single game instance) and run recovery passes.
3. `RuntimeAssets.prepare()` — unpacks `assets/runtime.zip` into
   `<filesDir>/runtime` only when its `.identity` file differs from
   `assets/runtime.sha256` (the SHA-256 of the zip itself); extraction is
   per-file-SHA-256-verified against `assets/runtime-manifest.json`, then marked
   atomic via `.identity`. This makes upgrades transactional.
4. Resolve mod directory if launched from ModManager; choose `user/` writable tree.
5. Verify content presence: `GameFolder.check()` (gameinfo) and `VpkValidator.validate()`
   (parses VPK v1/v2 headers + entries for the required depots).
6. Set environment for the engine:

   | Env var | Value |
   |---|---|
   | `APP_DATA_PATH` / `VALVE_GAME_PATH` | parent of the writable `user/` tree |
   | `APP_LIB_PATH` / `APP_MOD_LIB` | `getApplicationInfo().nativeLibraryDir` |
   | `SOURCEVR_GAME` / `SOURCE_GAME` | `portal2` |
   | `SOURCEVR_SHARED_CONTENT_PATH` | staged engine-content dir |
   | `SOURCEVR_WRITE_GAME_PATH` | writable user dir |
   | `EXTRAS_VPK_PATH` | staged runtime dir (mounted as extras VPK) |
   | `SDL_ANDROID_TRAP_BACK_BUTTON` | `1` |
   | `ANNIVERSARY_SHADER_OVERRIDE` / `ANNIVERSARY_SHADER_PATH` | set when the HL2 20th-Anniversary update shaders are detected (`AnniversaryShaderOverride.isRequired()`), pointing at the runtime's shader override dir |

7. Compute render size from the real display, cap height at the user's setting
   (default 720), derive width, force even numbers; pass through
   `LaunchArguments.build()` along with action/target (map hosting), user launch
   args (≤1200 bytes / 96 words, quote-aware parser), and the presence of
   `videoconfig_android.cfg`.
8. `super.onCreate()` — SDLActivity loads `libSDL2.so` + `liblauncher.so` and calls
   `LauncherMainAndroid` with the argument vector. The engine then boots with the
   staged search paths, finds `gameinfo.txt` (generated if a mod lacks one),
   mounts `pak01.vpk` depots + the runtime extras VPK, and starts the menu.

## Storage model (recovered from Storage.java)

- `Storage.root()` — app external files dir (fallback internal).
- `Storage.sharedRoot()` — `/sdcard/srceng` preferred for sharing content across apps
  and *emulators*: probes `Download/srceng`, `$MuMu12Shared/srceng`, `$MuMuShared`,
  `MuMuPlayerShared`, and raw `/sdcard`, `/mnt/shared` fallbacks. This fork clearly
  targets flat Android including MuMu player.
- `Storage.content()` / `Storage.engineContent()` — depot folders per profile
  (`ContentComponent` lists exact depots: PORTAL2, PORTAL2_UPDATE, PORTAL2_DLC1/2,
  PORTAL2_PLATFORM).
- `Storage.user()` — writable game dir per profile (cfg, saves); `.pending`/`.promotion`
  journaling for crash-safe imports (the `recover*` family restores interrupted
  transactions at next start).
- `Storage.customContent()` — optional user-overridable content root.

## Steam content acquisition (recovered from Steam*/.java)

- `SteamCredentialStore` — stores account name + password (realm-protected), plus
  Steam Guard codes flow in `SteamSession`.
- `SteamSession` — JavaSteam `SteamClient` with `SteamUnifiedMessages` services:
  - `ContentServerDirectory.getCDNAuthToken` / `getManifestRequestCode` — CDN auth
  - `PublishedFile` — workshop queries
  - logon via `LoggedOnCallback` (guard handling), `getDepotManifest`, decryption of
    manifest payload, chunk-wise download with resume from CDN servers
- `SteamDownloads` — resolves AppID 620 depot list, filters by OS (`windows` depot only
  in this target), deploys via `SteamInstallBridge` (atomic promotion + notice).
- `SteamWorkshop` + `SteamWorkshopInstall` — workshop item download for mods/maps
  (`WorkshopMaps` for map lists).
- Note: `SteamCatalog.appId()` maps 620→Portal 2, 220→HL2 — the multi-game logic is
  present but gated by `BuildTarget.PORTAL2_ONLY`.

## Engine identification (from binaries)

- `libserver.so` carries the banner `//========= Mapbase — https://github.com/mapbase-source/source-sdk-2013 ============//` — the game code branches from Mapbase's source-sdk-2013.
- Engine/game symbols for Portal-2-specific SourceVRPort systems:
  `CSourceVRPortal2PaintAtlas`, `ISourceVRPortal2PaintState002`,
  `C_OP_SourceVRPortal2RenderModels`, `SourceVRPortal2PaintBrushGeometry002`,
  `SourceVRPort private gamestats authoritative v1`.
- `libvrxr.so` contains the SGSR2 GLES integration (`SGSR2_CLAMPED_FETCH` macro,
  preflight/latched-feature error handling) and OpenXR path; flat mode uses the
  same lib's GLES upscaler.
- Video: `libvideo_bink.so` + FFmpeg 7.1.5 (LGPL, dynamic): demux/decode of retail
  `.bik` movies, `snd_dev_aaudio` additive mix for movie audio.
- Audio: AAudio output (`AAudioStreamBuilder_*` imports in libengine), plus
  `vaudio_opus`, `vaudio_minimp3`, and Steam Audio (libphonon) for spatialization.
- Toolchain fingerprints: clang 18 (NDK r27+ line, `+pgo, +bolt, +lto, +mlgo`),
  LLD 18.0.3; older NDK r21-era clang 8.0.7 for libengine/libSDL2 — mixed build.

## App-layer components (38 recovered classes)

See `docs/SOURCE_MAP.md` for the complete per-class index with roles and relations.

## Runtime layer contents (runtime.zip)

| Path | Purpose |
|---|---|
| `cfg/android_first_run.cfg` | default binds, joystick/touch cvars, fps/volume defaults |
| `cfg/touch_default.cfg` | full touch layout (move/look zones, portal blue/orange, use/jump/duck/zoom, quicksave, edit) |
| `resource/GameMenu.res`, `optionssubtouch.res` | menu + touch-settings UI panels |
| `materials/vgui/touch/*` | touch button textures (23 buttons, .vmt+.vtf) |
| `materials/dev`, `pp`, `scripted` | glow/halo/upscale/vignette/intro effects used by the flat renderer |
| `platform/resource/linux_fonts` | fonts for the GLES/flat path |
| `shaders/fxc/*.vcs` | 88 compiled shader caches (DX9-style names, GLES-consumed) |
| `vr_overlay/` | VR overlay panels + fonts (carried from the Quest fork, unused in flat) |
| `legal/` | licenses + provenance pins for everything above |

## Why shaders are staged at runtime

The 88 `.vcs` shader caches include two files >100 MB (`skin_ps20b` 134 MB,
`lightmappedgeneric_ps20b` 83 MB) — too big for GitHub blobs. They live unpacked in
`runtime-extracted/shaders/` and are pinned (with the entire runtime) by the zip's
SHA-256. A rebuild repacks them into `runtime.zip` — `docs/REBUILD.md` step 3.
