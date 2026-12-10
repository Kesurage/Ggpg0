# Rebuild guide — making a working APK from this repository

This guide produces an installable, engine-running APK using the prebuilt native
libraries, before any engine-source recovery is done. Two build paths are covered:
(A) full Gradle rebuild of the launcher around the stock libs, and (B) apktool
round-trip for minimal patch-level iterations.

**Honest scope:** the launcher Java in `app/src/main/java/` was recovered by jadx and
is close to compilable, but it is still decompiler output. It references
`in.dragonbra.javasteam` (JavaSteam), OkHttp, OkHttp coroutines artifacts, kotlinx
coroutines, BouncyCastle, protobuf, and Apache Commons — all present in the original
APK's DEX but not yet pinned in a `build.gradle`. Path (B) needs none of that; path (A)
requires assembling those dependencies (section 4).

## 0. Tool prerequisites

- JDK 17+, Android SDK (platform 35, build-tools), Android Gradle Plugin 8.8.2
  (recovered from `app-metadata.properties`), NDK for future native work (r27+)
- apktool 2.4.0+ (the input was decompiled with 2.4.0-261209)
- Python 3.9+ for runtime repack
- The original release zip for comparison: `Portal_2_Android_v0.1.9_src.zip`

## 1. Verify the runtime layer

```sh
cd runtime-extracted
sha256sum runtime.zip 2>/dev/null || true
# authoritative pin (app/src/main/assets/runtime.sha256):
# a00c01446932859a44cfce06d87ec796bf6250558c8ddd8009d34811e9c8d40a
```

If you modified anything under `runtime-extracted/` (cfg, materials, resource,
shaders — **not** `legal/ pins), repack:

```sh
cd runtime-extracted && zip -r -X ../runtime.zip . && cd ..
sha256sum runtime.zip   # record the new hash
cp runtime.zip app/src/main/assets/runtime.zip
sha256sum runtime.zip | cut -d' ' -f1 > app/src/main/assets/runtime.sha256
# regenerate app/src/main/assets/runtime-manifest.json (per-file sha256, same layout)
```

Keep `zip -X` (no extra attrs) and store compression for `.vcs` (the engine mmaps
them; the original zip used `compression method=store`).

> The two >100 MB shader caches (`shaders/fxc/skin_ps20b.vcs` 134 MB,
> `lightmappedgeneric_ps20b.vcs` 83 MB) are in the extracted tree; repacking them
> into `runtime.zip` restores the original single-file distribution. Never re-encode
> or "optimize" `.vcs` files — they are format-pinned compiled shader caches.

## 2. Path B first: apktool round-trip (fastest to a test install)

This reproduces the original APK from its own decompiled tree — best first target,
because it validates that our organization didn't break anything.

```sh
# from the repo root, rebuild the apktool input layout if needed:
#   app/src/main/AndroidManifest.xml + res + assets + libs → one folder, then:
apktool b <decompiled-folder> -o Portal2Android-rebuilt.apk
# sign (debug or your key):
apksigner sign --ks ~/.android/debug.keystore --out Portal2Android-signed.apk \
  Portal2Android-rebuilt.apk
adb install -r Portal2Android-signed.apk
```

Notes:
- Keep `android:extractNativeLibs="true"` and the `doNotCompress` list (apktool.yml
  stores it: classes*.dex, resources.arsc, baseline.prof/m).
- `original/` and `unknown/` (proto files, bouncycastle resources, okhttp
  native-image metadata) belong to the apktool structure — keep them when doing
  path B from the pristine zip.
- This path cannot change Java logic (DEX stays as-is) — use it for manifest, res,
  cfg, materials, and shader-cache experiments.

## 3. Path A: Gradle rebuild of the launcher

1. Create `app/build.gradle` (module) roughly as:

```gradle
plugins { id 'com.android.application' }
android {
    namespace 'com.sourceandroid.portal2'
    compileSdk 35
    defaultConfig {
        applicationId 'com.sourceandroid.portal2'
        minSdk 29
        targetSdk 35
        versionCode 10
        versionName '0.1.9'
        // flavor dimension used by the original: 'portal2'
    }
    defaultConfig { ndk { abiFilters 'arm64-v8a' } }
    sourceSets {
        main {
            manifest.srcFile 'src/main/AndroidManifest.xml'
            java.srcDirs = ['src/main/java']
            res.srcDirs = ['src/main/res']
            assets.srcDirs = ['src/main/assets']
            jniLibs.srcDirs = ['libs']   // arm64-v8a/*.so
        }
    }
    packagingOptions { jniLibs { useLegacyPackaging = true } } // extractNativeLibs
    buildTypes { release { minifyEnabled true } } // original shipped minified
}
```

2. Restore `app/src/main/java/org/libsdl/` from SDL2's `android-project` template at
   commit `e426bb80cb8c9c04737c980552a6cc3126b694b7` if the decompiled glue drifts
   from upstream (it should be near-identical; diff first).

3. Fix the decompiler seams. Known items from the pass over the code:
   - jadx `/* loaded from: … */` comments and `@Deprecated`-style annotations: harmless.
   - `LaunchArguments.parse/build` did not fully decompile (jadx "Method not
     decompiled" dumps). The logic is recoverable from the bytecode dump shown in
     the file comments (quote state machine + size caps + per-profile map switch).
     Rewrite it by hand following those comments; it is self-contained.
   - A few classes import `kotlin.*` intrinsics (e.g. `kotlin.UByte`) through jadx
     artifacts — remove and replace with Java equivalents.
   - `SteamSession` uses JavaSteam's `Steammessages*` protobuf builders —
     generated code must come from the JavaSteam artifacts (section 4), not be
     hand-copied.

4. Assemble first-party dependencies (section 4) and iterate:
   `./gradlew :app:assembleRelease` until only genuine code errors remain.

5. Sign + install as in path B.

## 4. First-party dependency reconstruction

The original APK bundled (from DEX package roots and `.version` files):

| Dependency | Version evidence | How to source |
|---|---|---|
| JavaSteam (`in.dragonbra.javasteam`) | package + protobuf set incl. 2025-era `steammessages_chat` | github.com/Longi94/JavaSteam (pick the release whose protobuf set matches `in/dragonbra/javasteam/protobufs`) |
| kotlinx-coroutines | 1.10.2 (`.version` files) | maven central |
| OkHttp (incl. okhttp-coroutines/native-image) | `okhttp3`, `okhttp` DEX roots + `META-INF/native-image/okhttp` | maven central, match PublicSuffixDatabase asset usage |
| BouncyCastle (`org.bouncycastle`) | x509 + picnic resources in `unknown/` | bcprov release with `pqc.crypto.picnic` (≥1.7x) |
| protobuf-java (`google/protobuf` protos as resources) | `com.google.protobuf` | match JavaSteam's required version |
| Apache Commons Lang | `StringUtils` import | commons-lang3 |
| AndroidX startup + tracing | 1.2.0 / 1.0.0 (`.version` files) | google maven |
| SDL2 Java glue | git e426bb80 | libsdl-org/SDL android-project |

Match versions by diffing decompiled class sets against the artifacts; when in
doubt, prefer the `.version` pins and protobuf shape over API stability.

## 5. Testing matrix

- Device/emulator with arm64 + GLES 3.0 (MuMu 12 explicitly probed by the launcher).
- First run: content import path (folder) — validate runtime staging
  (files land under `/sdcard/srceng` or app files), gameinfo detection, VPK checks.
- Steam path: AppID 620 depot download with a throwaway account on a dry-run slot.
- In-game: menu → new game (`sp_a1_intro1`), touch layout, save/load, quicksave
  button, back-button trap, movie playback (intro), paint/gel rendering, portals.

## 6. Where bugs will be fixed first (link to ROADMAP)

Launcher-layer bug classes: storage/import atomicity (`Storage.recover*`),
Steam resume, launch-arg validation, UI refresh (`LauncherActivity.render*`),
mod gameinfo generation. Engine-layer classes are in `docs/ROADMAP.md` — they
need the recode phase (symbol mapping) before they can be touched.
