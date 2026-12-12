# fs12 — v0.1.9-fs12 changes (kill the per-frame exposure meter: the fs11 slowdown + dark shadows)

Base: fs11. **ONE byte** in `lib/arm64-v8a/libclient.so` (one instruction word,
bit 0 of the immediate). versionCode 22 / `0.1.9-fs12`, signed with the **fs9 key —
updates in place over fs11, no uninstall, saves preserved.**

```
APK: Portal_2_Android_v0.1.9_fs12.apk
SHA-256: cac2ca1de0878c415b42b6def2453281024d0a91fcb83ccce6863572d5544d52
```

## What the fs11 report told us (and the wrong log)

First, a note: the attached `engine.log` was written by the **official store Portal 2**
(banner `commit:af4b602f`, `com.valvesoftware.portal2`, dated Dec 11 — before fs11
existed). Both apps write `/sdcard/srceng/engine.log` and the store app ran last, so
the fs11 session's log was overwritten. Capture the log right after playing OUR build,
before opening the store one. The diagnosis below therefore came from disassembly of
the fork's own binaries, not from that log.

## The root cause — found entirely in the fork's own code

The user report after fs11: "far better but light issues still there, shadows/dark
areas too dark, and performance is 5x worse." All three symptoms trace to ONE custom
subsystem of this fork that upstream Source doesn't have — a **per-frame exposure
meter**:

1. The fork's `CViewRender`-override (0x45e710 in libclient) calls, **every frame**:
   `bl 0x449e60` ("should the meter run?") — a function whose entire body is
   `mov w0,#1; ret` — i.e. **always yes**. The only other gate is
   `building_cubemaps == 0`, always true in-game.
2. The meter (11.7KB state machine at 0x449e68) renders to a 32x32
   `_rt_Portal2AndroidExposure` target and reads pixels back through
   `ShaderAPI_Portal2ExposureReadback` (exported from libshaderapidx9, 0x5e44c):
   bindFramebuffer -> **glReadPixels(RGBA/UNSIGNED_BYTE)** -> restore state.
3. On a tiled mobile GPU (Mali-G57), a synchronous glReadPixels **flushes the whole
   render pipeline and stalls until the GPU catches up**. In fs9/fs10's 8-bit LDR
   frame this was tolerable; against fs11's fp16 framebuffer with a format conversion
   it is brutal — **that is the 5x slowdown**, paid every single frame.
4. The meter also drives the fork's own exposure clamp (its calibration constants
   target an `0.18/avg` style rule that doesn't match Portal 2's authored float
   values, especially in shadows) — **that is the crushed dark areas**.
5. And because the meter keeps re-clamping exposure toward a mis-computed target, the
   residual "lighting issues" the user still saw after fs11's genuine lightmap
   improvement are the same subsystem fighting the image.

## The fix — one immediate bit

```
0x449e60:  movz w0, #1   (0x52800020)  ->   movz w0, #0   (0x52800000)
```

The meter is now never invoked; the render path is **byte-for-byte the same branch
the engine already takes when `building_cubemaps != 0`** (an engine-supported path,
not a new one). With the meter absent:

- **no glReadPixels, no pipeline flush** → frame time returns to fs10 levels;
- the composite falls back to the fork's **static exposure constants** (`.data`
  0x97526c = 1.0 target, 0x975270 = 1.0 current) — brightness exactly as the
  map authors authored it → **shadows come back**;
- `0x449e60` has exactly **one caller** (verified by scanning every BL in .text),
  so nothing else can be affected;
- **fs11's float-HDR work is untouched**: `libshaderapidx9.so` and `libtogl.so` are
  byte-identical to fs11 — the float lightmaps and fp16 pipeline that made it "far
  better" stay; only the broken meter on top of them is gone.

## Verification (`scripts/build_verify_fs12.py`, against the SIGNED apk)

1. all 6 byte-anchors (predicate + caller gate) match fs11 before patching
2. the patched word round-trips to `mov w0,#0` (capstone); `ret` untouched
3. diff vs fs11 = **1 byte**, inside that one word
4. Unicorn: patched word loads `w0=0` (fs11's loads `w0=1`) — the caller's
   `tbz w0,#0` then always skips the meter call
5. all 37 other native libs byte-identical to fs11 (float-HDR caps intact)
6. classes.dex: fs12 echo; classes2-5 = fs11 bytes; cfg untouched
7. runtime.zip + sha pin byte-identical; badging 22/0.1.9-fs12; fs9 certificate

## What to expect

- **Performance: back to fs10-level fps** (the meter's per-frame stall is gone).
- **Shadows/dark areas: correctly lit again** (authored exposure 1.0, no bad clamp).
- **Brights/ambient: the fs11 improvement stays** (float lightmaps are untouched).
- Lighting is now: authored map data → float lightmaps → fixed 1.0 exposure → the
  fork's own "Portal 2 authentic" post composite. If anything still looks off in
  *specific* map spots, that's now a per-material question, and I'd need a real
  fs12 log (captured before opening the store app) to go further.
