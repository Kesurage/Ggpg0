# Provenance record — input artifact

This recovery was produced from the release asset of this repository (tag `Useless-dc`):

- Asset: `Portal_2_Android_v0.1.9_src.zip` (asset id 861731962)
- Size: 70,548,377 bytes
- SHA-256: `7d205a89125fcfdf33fa75b248a7355f1be7601ddcd3d00048d9ec153e0533b8`
- Content: apktool 2.4.0-261209 decompile of `Portal_2_Android_v0.1.9.apk`
  (package `com.sourceandroid.portal2`, versionCode 10, minSdk 29, targetSdk 35)
- Extraction date: 2026-12-10 (workspace recovery session)

Tooling used for recovery:
- jadx 1.5.2 (DEX → Java; 6,470 classes recovered; launcher package retained,
  third-party DEX code dropped in favor of upstream artifacts)
- readelf/strings/nm over `lib/arm64-v8a/*.so` for engine identification
- unzip + sha256sum for runtime layer unpack and pin verification

In-repo references:
- Launcher source: `app/src/main/java/com/sourceandroid/`
- SDL glue: `app/src/main/java/org/libsdl/app/`
- Native libs: `app/libs/arm64-v8a/`
- Runtime layer (unpacked): `runtime-extracted/` (authoritative packed copy:
  `app/src/main/assets/runtime.zip`)
- apktool metadata of the original decompile: `docs/apktool-original.json`
