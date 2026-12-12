# fs10 — v0.1.9-fs10 changes (integer-HDR lightmap mode retired)

Base: fs9. **One instruction reverted** in `libtogl.so`. versionCode 20 /
`0.1.9-fs10`, signed with the **fs9 key — updates in place over fs9, no
uninstall, saves preserved.**

```
APK: Portal_2_Android_v0.1.9_fs10.apk
SHA-256: a3bc426e8fb2880d8634c0e57ce78e7b26f2805a92dd296cf71e1ffd57ffe614
```

## What the fs9 log proved (first real log from our own build — thank you)

The uploaded `logs/1-engine.log` (banner `0.5.1+9b82ea96-dirty` = our engine)
contains the smoking gun:

```
M4LM: lightmap page 0 512x256 hdrType=1 imageFormat=25
```

`hdrType=1` = **HDR_TYPE_INTEGER**, `imageFormat=25` = `RGBA16161616`. fs9's
caps change made the GPU report 16-bit-integer texture support, so the engine
entered the integer-HDR lightmap mode — **for the first time ever on this
port** — and that mode is structurally broken on the ToGL GL layer:

- `cmatlightmaps`' HDRI writer emits texels through
  `CPixelWriter::WritePixelNoAdvanceF`;
- for `IMAGE_FORMAT_RGBA16161616` the pixel writer does **not** set its float
  format flag (only 16F/32F formats do), so the fp32 branch packs the raw
  IEEE-754 **bits** of each 0..1 float into the u16 slots (its correctness
  assert is compiled out — the shipped cmdline includes `-hushasserts`);
- a 0.5 texel is float bits `0x3F000000` → slot gets `0x0000`. Almost every
  texel lands as zero with occasional low-mantissa sparkles, **no matter what
  the upload path does with them** — which is why fs8/fs9's upload-side fix
  could not save it;
- observed as near-black, glitching world lighting.

The stock app and our fs1 (the look confirmed good twice) run `hdrType=0` /
`RGBA8888` lightmap pages — the LDR writer packs proper 0..255 integers and
the GL upload is a plain RGBA8. Nothing in that path touches 16-bit formats.

## The fs10 change

```
0x50060: ldrb w8, [x9, #0x5ff]  ->  ldrb w8, [x9, #0x600]
```

`SupportInt16Format` again reports the stock `norm16` extension (absent on
Mali-G57) → integer-HDR gate closed → `m_MaxHDRType=NONE` → lightmap pages
return to 8-bit `RGBA8888`, the fs1/stock path.

Kept from fs9: the fs8 upload-guard fix (`0x91618`, reads `+0x5ff`
half_float) — dormant for lightmaps now, still correct for any genuine
16-bit-integer VTF upload; cfg v3 (no `mat_hdr_level`/`mat_dynamic_tonemapping`
lines, bloom 0.6, perf set, FPS counter).

Float-HDR (also correct on this GPU) was considered and **rejected**: it
requires un-slamming the engine's `SM3.0=false` OpenGL caps, which risks
flipping shader family selection (ps20b → ps30) against a shipped shader
cache that has no ps30 families — crash risk for no gain over the already
validated 8-bit look.

## Verification (`scripts/verify_fs10.py`, against the SIGNED apk)

1. caps word = stock `ldrb [x9,#0x600]`, guard word = fs9 `ldrb [x8,#0x5ff]`
2. diff vs fs9 = exactly the 2 bytes of the caps instruction
3. semantic: device has no `GL_EXT_texture_norm16` (from the fs9 log's
   GL_EXTENSIONS) → `SupportInt16Format=0` → `hdrType=NONE`
4. classes.dex: fs10 echo + fs9 cfg semantics; classes2-5 byte-identical to fs9
5. runtime.zip + pin + manifest byte-identical to fs9
6. all 37 other native libs byte-identical to fs9
7. signed with the fs9 key (in-place update over fs9)
8. badging 20 / 0.1.9-fs10

## What to expect in the next log

`M4LM: lightmap page 0 ... hdrType=0 imageFormat=0` — that line is the
proof the fix engaged. If it says anything else, send the log again and I'll
chase it with real data.
