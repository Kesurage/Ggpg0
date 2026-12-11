# fs9 — v0.1.9-fs9 changes (the lighting fix that actually engages)

Base: fs8. fs9 fixes **two bugs that made every previous lighting attempt
fail**, one in the shipped engine binary patch, one in our own config:

```
APK: Portal_2_Android_v0.1.9_fs9.apk   versionCode 19
SHA-256: aa766e8983e605c9d7574c647a9218618c6e32b4322038e554116cc54072388d
Signer: NEW fs9 key (fs5 key lost in sandbox recycle) — one-time uninstall.
```

## Bug 1 — fs8's binary patch read the wrong GPU-capability byte

The engine's GPU probe stores extension flags in `GLMRendererInfoFields` in
probe order (verified by disassembling the store chain at `0x73ea0..0x73f44`
in `libtogl.so` and decoding each extension string; the engine's own log line
`M4CAPS: norm16=%d colorBufferHalfFloat=%d` reads the same fields):

| offset | extension |
|---|---|
| +0x5fd | `GL_EXT_texture_compression_s3tc` |
| +0x5fe | `GL_EXT_texture_compression_s3tc_srgb` |
| **+0x5ff** | **`GL_EXT_color_buffer_half_float`** |
| +0x600 | `GL_EXT_texture_norm16` |

fs8's patched guard `ldrb w13, [x8, #0x5fe]` read **s3tc_srgb** — an
extension the target GPU (Mali-G57, GL_EXTENSIONS captured in the user's
engine.log) does **not** expose. The half-float upload branch never executed;
fs8 was byte-identical to fs7 at runtime. The fs8 release notes' claim that
this "was verified" referred to the conversion loop (which is correct) — the
*guard* selecting the loop was never emulated with the real struct offsets.

**fs9 fix A:** `0x91618: ldrb w13,[x8,#0x5fe]` → `ldrb w13,[x8,#0x5ff]`
(1 instruction, 2 bytes). PR#461's RGBA16→RGBA16F upload now actually
engages on GPUs with `EXT_color_buffer_half_float`.

**fs9 fix B (PR#461 hunk 2, previously missed):** `IDirect3D9::GetDeviceCaps`
fills `pCaps->SupportInt16Format` from `norm16` only (`ldrb w8,[x9,#0x600]`).
On Mali that is 0 → the materialsystem believes integer-16 textures are
unsupported and caps-level HDR takes the lowest path. fs9 changes the source
field to `+0x5ff`:

```
0x50060: ldrb w8,[x9,#0x600]  ->  ldrb w8,[x9,#0x5ff]
```

`SupportInt16Format = halfFloat` is a single-instruction approximation of
PR#461's `norm16 || halfFloat`; on every GLES3.2-class GPU (which must expose
half-float render targets) it is identical. A hypothetical norm16-without-
half-float GPU only loses integer-HDR caps and falls back to float HDR/LDR —
the same graceful fallback the engine already has.

## Bug 2 — fs7's `mat_hdr_level 0` was itself causing banding

`libengine.so` ships `mat_hdr_level` with **default "2"** (ConVar constructor
at `0x1d0a98`, default-string va `0x3aa9e` = `'2'`). With level ≥ 2 the engine
runs HDR: on GL `GetHDRType()` force-enables and, with float-HDR caps
(`CheckDeviceFormat(A16B16G16R16F)` returns S_OK on Mali), lightmap pages
allocate as `IMAGE_FORMAT_RGBA16161616F` — clean 16-bit float lightmaps.
This is what fs1 (the user-confirmed-good build) did by *not* setting the
cvar at all.

fs7's "pin LDR" theory (`mat_hdr_level 0`, `mat_dynamic_tonemapping 0` —
added because the GLES port "has no HDR framebuffer") forced
`HDR_TYPE_NONE` → `cmatlightmaps` allocates `IMAGE_FORMAT_RGBA8888` —
**8-bit** lightmap pages → banding, mis-tinted patches, atlas bleed. The
"lighting issues" reports begin exactly at fs7.

**fs9 fix C (cfg v3):** remove `mat_hdr_level 0` and
`mat_dynamic_tonemapping 0` from both cfg surfaces (RuntimeAssets smali
string and `runtime.zip cfg/android_first_run.cfg`). Kept: the P2ASW bloom
tuning (`mat_bloom_scalefactor_scalar 0.6`), the perf set
(`mat_reducefillrate 1`, `r_shadowrendertotexture 0`, threading, async
loads, shader cache), `cl_showfps 2`, `mat_picmip 0`, `mat_mipmaptextures 1`.

## What fs9 leaves byte-identical

- `classes2-5.dex` = fs1 bytes (dex-preservation discipline, fs5 lesson)
- all 37 other native libs = fs8 bytes; `libtogl.so` differs in exactly
  3 bytes inside the two patched instructions
- runtime.zip pin regenerated; 196 entries; manifest hashes updated

## Verification (`scripts/verify_fs9.py`, against the SIGNED apk)

1. 7 neighbor byte-anchors around both patch sites: OK
2. Both patched words round-trip to `ldrb [.., #0x5ff]`: OK
3. diff vs fs8 confined to the 2 instruction words (3 bytes): OK
4. Unicorn emulation of the real function bytes from the signed APK:
   - halfFloat=1 → u16→f16 conversion **160/160 bit-exact** vs numpy
     float16; output formats `GL_RGBA16F/GL_RGBA/GL_HALF_FLOAT`: OK
   - halfFloat=0 → old 8-bit fallback (`GL_RGBA/GL_UNSIGNED_BYTE`): OK
5. caps instruction decodes with imm12=0x5ff: OK
6. classes.dex: cfg v3 block + `version=0.1.9-fs9 code=19` echo; no
   `mat_hdr_level 0` / `mat_dynamic_tonemapping 0` anywhere: OK
7. runtime.zip sha pin + cfg entry + manifest hash: OK
8. badging 19/0.1.9-fs9, v1+v2 signatures (fs9 cert): OK

## Install — one-time uninstall (new signing key)

The fs5 keystore was lost when the build sandbox was recycled, so fs9 is
signed with a **new key** (`ggpg0-fs9.keystore`, alias `ggpg0`, store/key
pass `ggpg0-portal2-fs9`). Android refuses cross-signature updates, so
coming from fs5–fs8: **back up saves first if you want them** — saves,
shader cache and settings live under `/sdcard/srceng/` and normally survive
an uninstall, but copy the folder to be safe — then uninstall the old app,
install fs9. The keystore is attached to the release so it cannot be lost
again.

## Expectations

- World lighting: lightmap pages are 16-bit float (like fs1/stock), and any
  RGBA16 integer-HDR upload converts to half-float correctly instead of
  being crushed to 8 bits. Banding/tinting/bleed should be gone.
- Performance: unchanged from fs7/fs8 (threading, async loads, shader
  cache, reduced fill rate, no shadow RTT); FPS counter still in the corner.
- If anything still looks wrong, capture `/sdcard/srceng/engine.log`
  immediately after a session (before launching the official store Portal 2
  — both write the same file) and check the banner reads
  `SourceVRPort 0.5.1+9b82ea96-dirty`.
