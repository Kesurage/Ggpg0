# ggpg0 — Portal 2 Android (Source Engine) — Recovered Source & Fork Base

**What this is:** the organized, fork-able source recovery of the *Portal 2 Android* app
(`com.sourceandroid.portal2`, v0.1.9 / versionCode 10), originally distributed as an
apktool-decompiled package. Everything here was recovered from the
`Portal_2_Android_v0.1.9_src.zip` release artifact of this repository — no other source
was consulted.

**Status:** this is the *dig/organize* phase output, not a rebuildable project yet. The Java
launcher code decompiled cleanly and is almost re-compilable as-is; the native engine is
present as prebuilt binaries only, since the upstream engine repo (see below) is no longer
public. Read `docs/ROADMAP.md` before planning modifications.

## Why this repo exists

The app is a flat-Android (phone/tablet/emulator) port of Portal 2 that runs the real
Source engine natively via SDL2 — no PC streaming, no Wine. Its engine is the
SourceVRPort / source-engine-quest lineage, which carries Portal-2-specific engine
modifications (paint/gel rendering, portal render models, movie playback) on top of a
Mapbase (source-sdk-2013) base. The upstream **source code repository for the engine is
now private/unavailable** — only the pointer repo `tinsarfal/SourceVR` and its releases
remain public. This repository is therefore the working fork base: it documents the
binaries, recovers the app-layer source, and sets up the modification workflow for
fixing bugs in the next phases.

The runtime layer additionally carries complete legal provenance records (`runtime-extracted/legal/`)
for every third-party component it embeds (SGSR2, FFmpeg, portal gun mod assets, fonts),
including checksum pins for audit and rebuild.

## What is in the repository

```
ggpg0/
├── app/                        the Android launcher application
│   ├── src/main/
│   │   ├── AndroidManifest.xml  recovered manifest (activities, services, permissions)
│   │   ├── java/com/sourceandroid/   recovered launcher source (38 classes, jadx-cleaned)
│   │   ├── java/org/libsdl/app/      SDL2 Java glue (16 classes, upstream SDL source)
│   │   ├── res/                 recovered resources (launcher icon, theme, xml rules)
│   │   └── assets/              runtime.zip (31 MB, SHA-256 pinned) + pins
│   └── libs/arm64-v8a/          38 prebuilt native libraries (61 MB) — the engine
├── runtime-extracted/           contents of runtime.zip, unpacked for study
│   ├── cfg/                     android_first_run.cfg, touch_default.cfg
│   SDK LICENSE + provenance docs (FFmpeg 7.1.5 source pin, SGSR2 pin, portal-gun mod provenance)
│   ├── legal/                   and third-party notices
│   ├── materials/               touch-UI textures + world-screen effects
│   ├── platform/resource/       linux_fonts
│   ├── resource/                GameMenu.res, optionssubtouch.res
│   ├── shaders/fxc/            88 compiled Source shaders (.vcs, 325 MB)
│                           ... two of which exceed GitHub's 100 MB blob limit
│   └── vr_overlay/              VR overlay assets (fonts, panels) — carried, unused on flat
├── docs/                        README/ARCHITECTURE/SOURCE_MAP/REBUILD/ROADMAP
└── .gitignore
```

> **Note on `shaders/fxc`:** two shader caches exceed GitHub's 100 MB limit
> (`skin_ps20b.vcs` 134 MB, `lightmappedgeneric_ps20b.vcs` 83 MB), so they are
> **Git LFS is NOT used** — instead, they are stored unpacked under
> `runtime-extracted/shaders/` and documented in `docs/REBUILD.md`. The pinned
> `runtime.zip` in `app/src/main/assets/` is the authoritative copy of every runtime byte.
> Rebuilds must repack from the extracted tree or from runtime.zip — see REBUILD.md.

## Quick facts

| | |
|---|---|
| App ID / name | `com.sourceandroid.portal2` — "Portal 2 Android" |
| Version | 0.1.9 (versionCode 10) |
| Engine | Source (SourceVRPort / source-engine-quest lineage, Mapbase source-sdk-2013 base) |
| Renderer | GLES3 (`android:glEsVersion 0x30000`), SGSR2 upscaling, shaderapidx9/togl bridge |
| ABI | arm64-v8a only; native libs `extractNativeLibs="true"` |
| Min/target SDK | 29 / 35 |
| Audio | AAudio (engine + Bink movie paths), Opus & minimp3 decoders, Steam Audio (Phonon) |
| Content | Player-supplied Steam AppID 620 depots (download in-app via JavaSteam, or folder import) |
| Video | Bink `.bik` demux/decode via FFmpeg 7.1.5 (LGPL), no GPL/nonfree components |
| Build toolchain | NDK r27+ / clang 18 (LLD 18.0.3, PGO/LTO), Gradle 8.8.2, AGP 8.8.2 |
| Build flavor | `portal2` — `BuildTarget.PORTAL2_ONLY = true` (fork allows -game portal2 only) |
| Source pins | runtime.zip SHA-256 `a00c…c840`; SDL2 git e426bb80; FFmpeg 7.1.5 tarball pin; SGSR2 commit d926f074 |
| APK SHA-256 (src zip) | `7d205a89…0533b8` (this recovery's input artifact) |

## The two-layer fork strategy

Because the engine source is private, fork work proceeds in two layers:

1. **App layer (fully recovered, re-compilable now):** the 38-class launcher. It stages the runtime layer, imports game content, manages mods, and hands off to the native engine through SDL2 + `LauncherMainAndroid`. Fork goals here: fix launcher bugs, UI bugs, import/Steam-download bugs, storage handling. `docs/REBUILD.md` covers building this layer today with the prebuilt engine libs.

2. **Engine layer (binary-only, needs "recode"):** the 38 `.so` files. The engine is not rebuildable from this repository — the source is not included and upstream's repo is private. For engine work (the "we will fork it and remake a better one" phase), see `docs/ROADMAP.md`: reconstruct engine entry points by studying `libengine.so`/`liblauncher.so` (symbols intact, not stripped), mapping to public Mapbase/nillerusr source for matching functions, and building against a recovered source tree. `docs/SOURCE_MAP.md` lists every recovered class and every native library with its role, dependencies, and the build-id for cross-checking future builds.

## Legal notes

- Portal 2 and Source are properties of Valve Corporation. This is a fan-maintained recovery/fork project, not affiliated with or endorsed by Valve. The Source SDK license in `runtime-extracted/legal/LICENSE` applies to the engine lineage; it permits free distribution including this recovery.
- Portal 2 retail content (AppID 620) is never redistributed here. Players supply their own files; the launcher's Steam path downloads depots with the user's own credentials, and the folder-import path expects the user's own installation.
- Third-party licenses (SGSR2 BSD-3, FFmpeg LGPL 2.1 dynamic-link, GameBanana mod attribution, fonts) are preserved under `runtime-extracted/legal/`.

## Credits

- Engine: SourceVRPort / source-engine-quest team (engine, OpenXR path, VR features, Portal-2 paint systems)
- Launcher app layer: `com.sourceandroid` original authors
- JavaSteam by Longi94 (in.dragonbra) — Steam client protocol for content download
- PortalGun HD Remake mod (Matsilagi, Greenyred, Oleh Ivanov, Tessa Kitty) — the portal-gun runtime asset layer, per its GameBanana license
- Valve Corporation — the Source engine and Portal 2
