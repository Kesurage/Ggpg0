# fs8 — v0.1.9-fs8 changes (engine lightmap fix, binary PR#461 port)

Base: fs7 (cfg identical, no launcher/java changes). fs8 is a **binary
engine fix**: 88 bytes of ARM64 machine code inside `libtogl.so`.
versionCode 18 / `0.1.9-fs8`, signed with the fs5 key — updates in place
over fs6/fs7. classes2-5 stay byte-identical to fs1.

## How the engine was finally identified

fs7 shipped without a single usable log from our engine (all captured
`engine.log`s belong to the official store Portal 2 sharing
`/sdcard/srceng/`). The engine's own build stamp inside `libtier0.so`
identified it conclusively:

```
SourceVRPort 0.5.1+9b82ea96-dirty build=9b82ea96c089-dirty-8ae58b2adbd0
upstream=ed8209cc35c61fbd8ddff8480962a01c981eef2f
Clang 18.0.3 (Android NDK r27), waf build
```

i.e. the nillerusr/source-engine **CSGO branch** (ToGL GL translation,
waf) — the same family as tinsarfal/SourceVR — built by samuelscheffler,
upstream commit `ed8209cc` (2025-11-25).

## The lighting bug (root cause of every fs4→fs7 report)

In `libtogl.so`, `cglmtex.cpp`'s `convert_texture()` (static, inlined at
vaddr 0x91558 in our build) contains this fallback for GPUs without
`GL_EXT_texture_norm16` — Mali-G57 included (confirmed from the store
app's GL extension list on this exact phone):

```c
if (data && internalformat == GL_RGBA16 && !gGL->m_bHave_GL_EXT_texture_norm16)
    for (i...) { data8[i] = data16[i] >> 8; }        // throw away low byte
if (internalformat == GL_RGBA16 && !norm16)
    { internalformat = GL_RGBA; type = GL_UNSIGNED_BYTE; }  // 8-bit upload
```

Every world lightmap was reaching the GPU as 8-bit data with byte-shifted
values: banding, wrongly-tinted patches, light bleeding across lightmap
atlas pages. Config cvars cannot touch this — fs7 proved that.

Upstream had already diagnosed and fixed exactly this:
nillerusr/source-engine **PR#461** "fix shitted lightmap conversion",
authored against our exact base commit `ed8209cc`, merges
`EXT_color_buffer_half_float` into the decision (Mali-G57 has it) and
uploads half-floats: `GL_RGBA16F / GL_RGBA / GL_HALF_FLOAT`, converting
`u16 → float/65535 → f16` in place. (PR#476 "improve GLES stability" and
PR#498 shadow-format tweaks were also reviewed; #476 is UI/input
console work we can't ship in a binary patch, #498 targets Quest-era
shadow RT formats.)

## The binary patch (scripts/patch_fs8_libtogl.py)

22 hand-encoded A64 instructions replace the destroy-and-downgrade
fallback at 0x91610..0x91668 (the old scalar `>>8` loop and its
vectorized clone's entry; the 8-bit path is *kept* for GPUs with no
half-float extension, matching upstream's condition):

```
91610: b.lt  0x91674          ; count<1 -> untouched keep-path (orig insn)
91614: ldr   x8, [x8]         ; x8 = GLMRendererInfoFields*
91618: ldrb  w13, [x8,#0x5fe] ; m_bHave_GL_EXT_color_buffer_half_float
9161c: cbz   w13, 0x91668     ; no ext -> old 8-bit fallback
91620: mov   w13, #0x37800000 ; 2^-16
91624: fmov  s13, w13
91628: mov   x10, xzr
9162c: ldrh  w11, [x5, x10, lsl #1]      ; loop:
91630: ucvtf s0, w11                     ;   f = u16
91634: fmul  s0, s0, s13                  ;   f *= 1/65536
91638: fcvt  h0, s0                       ;   f16 = f
9163c: str   h0, [x5, x10, lsl #1]        ;   in-place store
91640: add   x10, x10, #1
91644: cmp   x10, x9
91648: b.lt  0x9162c
9164c: mov   w8, #0x881A   ; GL_RGBA16F -> internalformat
91654: mov   w8, #0x1908   ; GL_RGBA     -> format
9165c: mov   w8, #0x140B   ; GL_HALF_FLOAT -> type
91664: b     0x916a8       ; epilogue
```

(Scale is 1/65536 = 2^-16, an exact power of two; upstream divides by
65535 — a 0.0015% relative difference, imperceptible in lightmap values,
that keeps the loop at 6 instructions inside the available 88 bytes.)

Struct member offsets were derived from the binary itself: the
GLMRendererInfoFields probe code at 0x73ed0/0x73f00 checks
`"GL_EXT_color_buffer_half_float"` then `"GL_EXT_texture_norm16"` and
stores results at +0x5fe / +0x600 respectively (store order verified by
disassembly); the loop reads the same +0x5fe/+0x600 fields via the
global at 0xde7b0.

## Verification (scripts/verify_fs8.py, against the SIGNED apk)

- byte-exact anchors on all untouched boundaries (function epilogue,
  8-bit fallback block, entry compares) before patching;
- every one of the 22 words disassembled back to its intended
  instruction (capstone round-trip);
- the patched loop **executed in an ARM64 emulator (Unicorn)** on 160
  reference samples spanning 0..65535: 160/160 outputs bit-identical to
  Python float16 conversion, and the three output slots verified as
  `RGBA16F/RGBA/HALF_FLOAT` — re-run on the .so *extracted from the
  signed APK*;
- diff vs fs7 confined to the 88-byte patched region (83 bytes actually
  change); all 37 other engine libs byte-identical to fs7;
- classes.dex: only the flavor echo (`fs8 code=18`) differs from fs7;
  classes2-5 byte-identical to fs1;
- runtime.zip pin valid, fs7 cfg v2 intact (bloom 0.6, hdr pin, tonemap
  off, shadow RTT off, reducefillrate, cl_showfps 2);
- v1+v2 signatures, fs5 cert `efc4f5…`, badging 18/0.1.9-fs8.

## Why p2asw/p2go could not be merged (audit record)

- **EpicSentry/P2ASW**: Windows x86 VS2013, Alien-Swarm-branch, D3D9-only
  fxc shaders, no Android/ARM64/GLES code, no compiled artifacts.
- **CSGOPorts/p2go_src + p2go_game + p2go_lib + p2go_thirdparty**
  (audited in full): "Portal 2 (ASW) in CSGO", Windows VS2019; prebuilt
  libs for win32/linux32/linux64/osx only; zero Android/ARM64 content.
  Players of "Portal with the p2asw system" run compiled PC DLLs against
  an engine they also build — inapplicable to a prebuilt ARM64 GLES APK.
- The audit indirectly produced this fix: it established the engine's
  true lineage (CSGO-branch ToGL), which led to the upstream lightmap
  PR trail. fs7's `mat_bloom_scalefactor_scalar 0.6` remains the one
  portable data piece from P2ASW.

## The log problem (unchanged, advice repeated in release notes)

Both our app and the store Portal 2 write `/sdcard/srceng/engine.log`;
"Send logs" collects whichever ran last. To capture OUR engine's log:
after a session, before launching the store app, copy
`/sdcard/srceng/engine.log` — the banner must read `SourceVRPort 0.5.1`.
