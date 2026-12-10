# Building the APK (resource-only rebuild path)

This is the **fast path** used for v0.1.9-fs1 (the fullscreen/notch fix): rebuild the
APK around the original, byte-identical `classes*.dex`. No Gradle, no Android SDK —
only JDK + apktool + Android build-tools (zipalign/apksigner).

Use this path whenever your changes touch only:
- `res/**` (styles, layouts, drawables, xml)
- `AndroidManifest.xml` (activities, themes, attributes)
- `assets/**` (runtime.zip, configs, shader caches)
- `lib/**` (swap prebuilt native libs)
- `unknown/**` (unknownFiles map in `apktool.yml`)

For **Java code changes**, this path cannot recompile DEX — the launcher source in
`app/src/main/java/` is reference material for now; DEX recompile needs the Gradle
rebuild in `docs/REBUILD.md` (Phase 1 of `docs/ROADMAP.md`).

## Prerequisites

```sh
scripts/bootstrap_build_tools.sh          # apktool 3.0.3 + build-tools r34
```

## Build steps

```sh
# 0. Start from the original decode (the release zip's Portal_2_Android_v0.1.9_src)
#    and a copy of app/src/main content from this repo.

# 1. Prepare the official-apktool build tree with current fixes applied.
#    The script: copies the decode, converts the custom-fork apktool.json to
#    apktool.yml, relocates stray root entries (kotlin/, META-INF/services/,
#    .nomedia) into unknown/ with map entries, applies the styles.xml
#    fullscreen/notch fix, and bumps versionCode/versionName.
python3 scripts/prepare_build_tree.py

# 2. Build
java -jar work/tools/apktool.jar b work/build-0.1.9-fs1 \
  -o work/Portal_2_Android_v0.1.9_fs1-unsigned.apk

# 3. Zipalign (4-byte; -p for .so page alignment)
work/tools/android-14/zipalign -f -p 4 \
  work/Portal_2_Android_v0.1.9_fs1-unsigned.apk \
  work/Portal_2_Android_v0.1.9_fs1-aligned.apk

# 4. Sign (create keystore once; KEEP IT — future updates must be signed with it)
keytool -genkeypair -v -keystore work/ggpg0-release.keystore -alias ggpg0 \
  -keyalg RSA -keysize 4096 -sigalg SHA256withRSA -validity 10000
work/tools/android-14/apksigner sign \
  --ks work/ggpg0-release.keystore \
  --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled false \
  --out work/Portal_2_Android_v0.1.9_fs1.apk \
  work/Portal_2_Android_v0.1.9_fs1-aligned.apk

# 5. Verify
work/tools/android-14/apksigner verify --verbose \
  --min-sdk-version 23 work/Portal_2_Android_v0.1.9_fs1.apk
work/tools/android-14/aapt2 dump badging work/Portal_2_Android_v0.1.9_fs1.apk | head
```

## The fullscreen/notch fix (v0.1.9-fs1)

Root cause: `GameTheme` set `android:windowLayoutInDisplayCutoutMode` to `never`,
which letterboxes the window inside the safe display area. On notched/punched-hole
devices the window stops short of the cutout, leaving the notch strip black.

Fix: change the item to `shortEdges` in `res/values/styles.xml` (both in the repo
copy under `app/src/main/res/` and in the built tree). The window then extends into
the cutout region edge-to-edge. Immersive system-bar hiding is already handled by
the SDL glue (sticky immersive, `setSystemUiVisibility(5894)`, reapplied on focus
change and on visibility change while `mFullscreenModeActive`).

Notes:
- `always` would also work on most devices but can overlap a centered cutout on
  some 2020-era panels; `shortEdges` is the safe choice for a landscape game.
- `GameActivity` is `sensorLandscape`; with `shortEdges` the notch side alternates
  with rotation — that is correct edge-to-edge behavior and matches what the
  engine's touch layout expects.
- The launcher (`LauncherActivity`, `AppTheme`) is intentionally left as-is: it is
  a scrolling UI, and system bars there are fine (the launcher keeps
  `statusBarColor`/`navigationBarColor` styling).

## Signing continuity

The v0.1.9-fs1 release is signed with a new self-signed keystore generated for this
fork (`work/ggpg0-release.keystore`, alias `ggpg0`, RSA-4096). The original APK's
signing key is not in the release materials, so this build installs as a **fresh
install** (not an in-place update of the original). All future ggpg0 builds must be
signed with this same keystore so they update in place over fs1.

## Verify pipeline used for fs1

- Re-decode of the built APK: manifest/resources decode clean, `shortEdges` present.
- All 5 `classes*.dex` byte-identical to the original decode (SHA-256 match).
- All 130 expected entries present (dex, libs, assets, kotlin_builtins, services,
  protos, bouncycastle resources, .nomedia, baseline.prof/m).
- `zipalign -c 4` passes; apksigner v1+v2 verify (v1 checked at min-sdk 23).
- aapt2 badging: package `com.sourceandroid.portal2` versionCode 11 versionName
  `0.1.9-fs1`, minSdk 29 targetSdk 35, arm64-v8a.
