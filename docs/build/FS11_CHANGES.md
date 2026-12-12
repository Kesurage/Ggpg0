# fs11 — v0.1.9-fs11 changes (REAL HDR: the float-HDR pipeline, properly enabled)

Base: fs10. **Three instruction words** in `lib/arm64-v8a/libshaderapidx9.so`.
versionCode 21 / `0.1.9-fs11`, signed with the **fs9 key — updates in place
over fs10, no uninstall, saves preserved.**

```
APK: Portal_2_Android_v0.1.9_fs11.apk
SHA-256: 7c2d50cb312dfff067d96d8a150810810bcf4de5c943a2c8170e02e61e600cc9
```

## Why: fs10 was stable but flat — by design

fs10 retired the broken integer-HDR mode by dropping 16-bit-int texture caps,
which put lightmaps on the engine's **LDR path**: 8-bit `RGBA8888` pages, no
exposure pipeline, light values clamped to 1.0, 256 lightmap levels. The user
report after fs10 ("bugs somewhat fixed, but ambient and bright issues") is
exactly the signature of that path: flat brights, banded gradients. Portal 2's
maps are authored for HDR — this release makes the real thing work.

## Why float HDR is the right mode on this device

The engine has three HDR modes. The decision lives in
`ComputeCapsFromD3D` (`shaderdevicedx8.cpp`, upstream ed8209c):

| mode | lightmap page | status on ToGL/GLES |
|---|---|---|
| `HDR_TYPE_NONE` | `RGBA8888` | what fs10 and stock ship — flat |
| `HDR_TYPE_INTEGER` | `RGBA16161616` | **structurally broken** (fs9: the HDRI writer packs raw IEEE-754 float *bits* into int16 slots; its assert is compiled out) |
| `HDR_TYPE_FLOAT` | `RGBA16161616F` | **correct AND highest quality** — the pixel writer sets its `PIXELWRITER_USING_16BIT_FLOAT_FORMAT` flag for 16F, packs true fp16; ToGL maps `A16B16G16R16F` → native `GL_RGBA16F` with **zero conversion** |

Float HDR is Valve's own choice for CSGO-on-OpenGL; it is the only mode that
is both structurally correct on this GL port and better than LDR. And the
fs9 session log proves this device can run the whole HDR pipeline: the HDR
switch, dynamic exposure and tonemapping all engaged (`HDRSWITCH`,
`P2_ANDROID_EXPOSURE ... dynamic=1`). Mali-G57 has `GL_EXT_color_buffer_half_float`
plus filterable/blendable fp16 — verified in the user's captured GL_EXTENSIONS.

## The 3-word patch (all in `libshaderapidx9.so`, nothing else changes)

The compiled decision at `0x65d18–0x65d7c` decodes to:

```
bSupportsFloatHDR  = float16Textures && float16RTs  (both OK on Mali)
                     && m_SupportsShaderModel_3_0   <- slammed FALSE on all GL builds
                     && !X360
if (bSupportsFloatHDR && mat_hdr_level == 3)  HDRType = FLOAT
else if (bSupportsIntegerHDR)                HDRType = INTEGER
else                                         HDRType = NONE      <- where we were
```

```
0x65d20: tbz  w8, #8, ...  ->  nop            # drop the SM3.0 slam term
0x65d44: cmp  w10, #3      ->  cmp  w10, #2    # level==2 (port default) selects FLOAT
0x65d48: csinc w10, w9, wzr, ne -> cset w10, eq  # NE (level 0/1/3) -> fall to NONE,
                                               # NEVER to INTEGER (the fs9 bug can't recur)
```

The SM3.0 *caps bit itself stays false everywhere else*: dxlevel stays 90,
shader families stay `*_ps20b` (what the shipped shader cache contains), zero
shader-selection risk. Integer-HDR becomes unreachable at any cvar value.
`libtogl.so` is untouched: fs10's norm16 caps revert and fs9's halfFloat
upload guard both stay.

## Verification (`scripts/verify_fs11.py`, against the SIGNED apk)

1. all 16 byte-anchors + 3 patch sites OK; patched words round-trip
2. diff vs fs10 = 7 bytes in exactly the 3 words
3. **Unicorn emulation of the real patched bytes from the signed APK**:
   - probes OK, SM3=0, level=2 → `m_HDRType=2 FLOAT, m_MaxHDRType=2 FLOAT` ✓
   - level=3 (manual) → NONE ✓
   - level=0 (HDR off) → NONE ✓
   - filter or RT probe fails → integer fallback, unchanged ✓
4. `libtogl.so` byte-identical to fs10; all 37 other libs byte-identical
5. classes.dex: fs11 echo; cfg v3 untouched; classes2-5 = fs10 bytes
6. runtime.zip + sha pin + manifest byte-identical to fs10
7. badging 21/0.1.9-fs11; fs9 certificate (in-place update over fs10)

## What to expect

- **Lighting**: lightmap pages become `RGBA16161616F` — the next log should
  read `M4LM: lightmap page 0 ... hdrType=2 imageFormat=24`. That line is the
  proof the new path engaged.
- **Brights**: render targets become fp16, so exposure adaptation, HDR bloom
  (tuned 0.6) and >1.0 light values actually have headroom — this addresses
  the "bright issues" directly.
- **Performance**: fp16 RTs are native on Mali-G57 (no conversion, no
  fallback path); fillrate cost of the exposure pass is modest. The FPS
  counter stays on — if fps drops hard in open areas, send the log and we
  can gate the exposure pass.

If anything looks wrong, capture `/sdcard/srceng/engine.log` right after the
session (before opening the store app) and check the `M4LM` line.
