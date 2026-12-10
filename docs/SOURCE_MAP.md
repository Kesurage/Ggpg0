# Source map — recovered launcher classes & native libraries

Everything in this index was recovered from the v0.1.9 APK. Java paths are relative to
`app/src/main/java/`; native libs are in `app/libs/arm64-v8a/`.

## Launcher classes (com.sourceandroid, 38 files, 9,799 lines)

### Entry points & lifecycle
| Class | Lines | Role |
|---|---|---|
| `LauncherActivity` | 1461 | Main UI: renders status, tools, session rows; Steam login dialogs; import/launch flows; log sharing |
| `GameActivity` | 216 | SDLActivity subclass — engine bootstrap: profile, runtime staging, env vars, launch args, JNI handoff |
| `ModManagerActivity` | 255 | Installed-mods browser (enable/disable/delete/launch) |
| `SteamDownloadActivity` | 411 | Depot download UI (login → depot picker → progress → install) |
| `LogShareProvider` | 28 | ContentProvider exposing diagnostics logs for sharing |
| `ImportService` | 74 | Foreground service wrapping folder imports (dataSync type) |
| `SteamDownloadService` | 358 | Foreground service wrapping Steam downloads (resumable) |

### Content model
| Class | Lines | Role |
|---|---|---|
| `GameContentProfile` | 90 | Catalog of 6 game profiles (hl2/portal/portal2/ep1/ep2/lostcoast) with Steam AppIDs and depot lists; this build gates to PORTAL2 |
| `ContentComponent` | 75 | Enum of Steam depots per game (PORTAL2, PORTAL2_UPDATE, DLC1/2, PLATFORM…) |
| `GameFolder` | 96 | gameinfo.txt generation/check for installed content and mods |
| `VpkValidator` | 74 | VPK v1/v2 header + entry validation (magic 0x1437209140, size caps) |
| `SteamCatalog` | 65 | AppID mapping (620↔portal2, 220↔hl2), depot definition filtering |
| `CustomContentName` | 20 | Sanitizes user content names |
| `WorkshopMaps` | 74 | Extracts playable maps from workshop items |

### Storage
| Class | Lines | Role |
|---|---|---|
| `Storage` | 489 | Roots (app/shared/emulator paths), content/user dirs, file lock, crash-safe recover/promote journaling |
| `LocalFolder` | 476 | SAF document-tree browsing for folder import (queries, icons, copy) |
| `DocumentSource` | 59 | Abstraction over SAF vs plain File sources |
| `CopyImporter` | 65 | Streams SAF/folder content into staging |
| `MoveImporter` | 272 | Move-based import with rename fallback and promotion |
| `RuntimeAssets` | 184 | runtime.zip staging: identity check vs runtime.sha256, per-file SHA-256 vs runtime-manifest.json, atomic marker |
| `LogBundle` | 58 | Collects logs + device info for diagnostics |
| `Skin` | 619 | Launcher skin/theme model (colors, drawables) — launcher UI rendering |

### Steam integration (JavaSteam: in.dragonbra.javasteam)
| Class | Lines | Role |
|---|---|---|
| `SteamSession` | 556 | Logon (guard codes), callbacks, CDN auth tokens, depot manifests, chunk downloads |
| `SteamDownloads` | 342 | AppID 620 depot resolution, download plans, resume |
| `SteamTransfer` | 143 | Move downloaded chunks into install layout |
| `SteamInstallBridge` | 47 | Atomic install promotion + user notice |
| `SteamFiles` | 58 | Depot file layout helpers |
| `SteamCredentialStore` | 59 | Account credentials storage (guard realm) |
| `SteamWorkshop` | 96 | Workshop query/download |
| `SteamWorkshopInstall` | 46 | Workshop item installation |
| `GameMod` | 474 | Mod model: id, name, version, launch args, userDirectory, gameinfo generation |

### Launch plumbing
| Class | Lines | Role |
|---|---|---|
| `LaunchArguments` | 248 | Quote-aware user-arg parser (1200 B / 96 words caps), engine cmdline build, per-profile default maps |
| `ModManager` | 629 | Mod registry (scan, CRUD, enable state) |
| `AnniversaryShaderOverride` | 60 | Detects HL2 20th-Anniversary content; selects shader override dir |
| `BuildTarget` | 12 | `PORTAL2_ONLY = true` — flavor gate |
| `BuildConfig` | 18 | APPLICATION_ID, VERSION 0.1.9 / code 10, FLAVOR portal2 |

## SDL2 Java glue (org.libsdl.app, 16 classes, 2636 lines)

Standard SDL2 activity glue (upstream commit `e426bb80`): `SDLActivity` (1205 l),
`SDLSurface`, `SDLAudioManager`, `SDLControllerManager`, joystick/haptic handlers,
`SDLInputConnection`, `SDLMain`. `GameActivity` overrides `getLibraries()` →
`{SDL2, launcher}` and `getMainFunction()` → `LauncherMainAndroid`.

## Native libraries (38, arm64-v8a)

### Engine core
| Library | Size | Role |
|---|---|---|
| `libengine.so` | 7.9 MB | engine.dll: frame loop, renderer host, server/client loop, cvars, cmd |
| `liblauncher.so` | 462 KB | LauncherMainAndroid entry; cmdline parsing; boots engine with env config |
| `libclient.so` | 9.9 MB | portal2 client.dll: HUD, viewmodels, prediction, paint/particles VR ops |
| `libserver.so` | 12.9 MB | portal2 server.dll: entities, vscript, gamestats; Mapbase banner present |
| `libvphysics.so` | 1.5 MB | IVP-based physics |
| `libstudiorender.so` | 731 KB | model rendering |
| `libdatacache.so` | 503 KB | model/data caching |
| `libscenefilecache`/`libsoundemittersystem`/`libinputsystem` | — | engine services |
| `libvtex_dll.so` | 1.2 MB | texture runtime compile |
| `libvgui2.so` + `libvguimatsurface.so` + `libGameUI.so` | — | VGUI + menus |
| `libServerBrowser.so` | 1.7 MB | server browser (LAN/internet) |
| `libmaterialsystem.so` | 1.3 MB | materials, procedural shaders |
| `libshaderapidx9.so` + `libstdshader_dx9.so` + `libtogl.so` | — | DX9→GLES translation layer (ToGL) |
| `libfilesystem_stdio.so` | 598 KB | VPK/loose file mounting, search paths |
| `libvstdlib.so`, `libtier0.so` | — | Valve stdlib, core, crash reporting |
| `libsteam_api.so` | 8 KB | Steam API shim |

### Platform & peripherals
| Library | Size | Role |
|---|---|---|
| `libSDL2.so` | 1.0 MB | windowing/input/audio glue (git e426bb80) |
| `libvrxr.so` | 423 KB | OpenXR + SGSR2 GLES upscaler + VR overlay |
| `libopenxr_loader.so` | 1.7 MB | OpenXR loader |

### Media
| Library | Size | Role |
|---|---|---|
| `libvideo_bink.so` | 206 KB | Bink movie playback via FFmpeg |
| `libavcodec/avformat/avutil/swresample/swscale.so` | — | FFmpeg 7.1.5 (LGPL) |
| `libvaudio_opus.so`, `libvaudio_minimp3.so` | — | voice/music decode |
| `libphonon.so` | 7.0 MB | Steam Audio spatialization |
| `libc++_shared.so` | 1.3 MB | LLVM libc++ |
| `libzstd-jni-1.5.7-6.so` | 604 KB | zstd (used by VPK v2 decompression path) |

## Where the engine source would live

The upstream tree (source-engine-quest) is private. For recoding, use
`docs/ROADMAP.md`'s strategy: symbol-diffing against public lineage repos:
- `nillerusr/source-engine` (2017 engine leak, Android port; the user's fork
  `Kesurage/source-engine` with `sourcevr` branch is a relative of this lineage)
- `mapbase-source/source-sdk-2013` (game-code base, banner in libserver.so)
- Gistix/portal2vr lineage for VR-side behavior references

## jadx artifacts removed during cleanup

- `R.java` (resource IDs — regenerated by aapt at build time)
- `*ExternalSynthetic*` lambda bridges (recreated by modern javac/Kotlin)
