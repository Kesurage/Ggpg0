# Snapdragon Game Super Resolution 2 provenance

The files in this directory are unmodified copies of Qualcomm's recommended
two-pass fragment-shader SGSR2 implementation, pinned to upstream commit
[`d926f074bcb9d714e179f1ce0fcb9ee2eeb5074e`](https://github.com/SnapdragonGameStudios/snapdragon-gsr/tree/d926f074bcb9d714e179f1ce0fcb9ee2eeb5074e/sgsr/v2/include/glsl_2_pass_fs).

| File | Upstream SHA-256 |
| --- | --- |
| `LICENSE` | `bc496633d3db8c6ca1362216ec382d361b69c7d5518acd6bbfd91503febfb3ef` |
| `sgsr2_vertex.vs` | `1d7def4ab038af7a9cc059d58205dd66b8068d8dce8535d6e8effacbf269617d` |
| `sgsr2_convert.fs` | `5504dd0764297816732a25fbdeaa9ab163610739354666b7df95cf16a89f7d23` |
| `sgsr2_upscale.fs` | `13134b92549de6e61a34e8ca2dd4b66389a75a8b60a4525c2d6c4857fd9abf71` |

The runtime embeds the same shader text via `sgsr2_embedded.h`. Before compilation
`xr_sgsr2.cpp` performs OpenGL ES qualifier adaptation: Vulkan's `set = 0` layout
qualifier and the Vulkan-only `readonly` uniform-block qualifier are removed,
and the vertex shader's existing `texCoord` output receives explicit location
zero to match the fragment shaders' existing location-zero input.
Selecting `REQUEST_NDC_Y_UP` uses Qualcomm's existing conditional path; it does
not change the shader algorithm.

The 2026-08-26 GLES integration also replaces each `texelFetch(` call in the
compiled string with `SGSR2_CLAMPED_FETCH(` and injects this precise definition:

```glsl
#define SGSR2_CLAMPED_FETCH(s,p,l) texelFetch(s,clamp((p),ivec2(0),textureSize(s,l)-ivec2(1)),l)
```

Reason: the Upscale kernel fetches `InputPos +/- 1` at image borders, and its
jittered UV can become exactly 1.0. Texel fetches ignore sampler wrapping and
out-of-bounds results are undefined under
[GLES 3.2 section 11.1.3.2](https://registry.khronos.org/OpenGL/specs/es/3.2/es_spec_3.2.pdf).
This integration-only edge extension selects the nearest valid edge texel,
without changing interior samples, precision, weighting or temporal math. It
requires no extra texture/pass and applies at every source rung. The on-disk
vendor files, pinned commit, embedded copies and BSD-3-Clause license are
unchanged; no upstream version is silently substituted.

### Local reactive-coverage delta (2026-08-26)

The pinned two-pass variant has no application reactive-mask input. Resetting
the entire eye whenever a particle, changing morph, new object, or water draw
has no exact predecessor prevented temporal accumulation in Quest diagnostics.
The GLES compilation adapter now makes the following **local algorithm delta**;
this is not represented as unmodified Qualcomm behavior:

- The existing RG16F adapter reserves encoded X = -1 for current geometry whose
  history must not be reused. Qualcomm's nonnegative encoded motion and zero
  static sentinel are unchanged. No extra texture is allocated.
- Convert dilates negative X over a clamped 3x3 source neighborhood to cover the
  five-tap color footprint. It writes this rejection bit to the unused alpha of
  `MotionDepthClipAlphaBuffer`, and takes the maximum of it and depthclip.
- Upscale reads that alpha and the previous RGBA16F history alpha. Either
  positive mask forces alpha = 1 (only the spatial current-frame result). The
  next history stores only the current rejection bit. Thus old unsupported
  content cannot persist after its geometry disappears; rejection clears after
  one clean replacement frame. Ordinary pixels keep the original temporal math.

The exact replacements live in `AdaptOfficialShader` in `vrxr/xr_sgsr2.cpp` and
are compiled verbatim by `vrxr/tests/sgsr2_shader_compile_test.py`. The on-disk
vendor sources and embedded hashes above remain unchanged. BSD-3-Clause permits
this adaptation; all copyright/license notices remain, no additional license or
upstream revision is introduced. Device quality/performance certification is
recorded separately in the production report, not inferred from syntax tests.

Source-copy, neutral-velocity encoding, and
history-to-output transfer are integration glue and are separate programs or
fixed-function copies, not modifications to SGSR2's two algorithm passes.

The encoded velocity adapter uses `RG16F`, matching the official sample's
[`R16G16_SFLOAT` velocity attachment](https://github.com/SnapdragonGameStudios/adreno-gpu-vulkan-code-sample-framework/blob/8177ad3c0498cc92a2588ef6c170148cbcf7ae16/samples/sgsr2/code/main/sgsr2_context_frag.cpp#L301-L306).
This precision is material: Qualcomm's biased zero `32767/65535` is not exactly
representable in UNORM8 and would decode to a false nonzero vector after
quantization. The all-zero RG16F texel remains Qualcomm's invalid/static
sentinel, while a valid stationary dynamic sample stores the biased centre.

The algorithm's owned input color, low-resolution intermediate, and both
full-resolution history/output textures are `RGBA16F`. Qualcomm's v2
[integration specification](https://github.com/SnapdragonGameStudios/snapdragon-gsr/blob/d926f074bcb9d714e179f1ce0fcb9ee2eeb5074e/sgsr/v2/README.md#2-pass)
permits any RGBA type for the marked color textures, but requires `InputColor`,
`PrevHistory`, `SceneColorOutput`, and `HistoryOutput` to use the same format.
Because this integration normalizes input color to `RGBA16F`, its temporal
histories and official-pass output use `RGBA16F` as well. Only after the
official Upscale pass has produced and stored that history does fixed-function
presentation copy it into the caller's OpenXR swapchain format. This final
presentation conversion is outside the temporal algorithm and never feeds the
next frame's history.

| Qualcomm-marked role | Integration resource | Format |
| --- | --- | --- |
| `InputColor` | owned low-resolution color | `RGBA16F` |
| `InputVelocity` | owned low-resolution encoded dynamic velocity | `RG16F` |
| `PrevHistory` | current ping-pong history read target | `RGBA16F` |
| `SceneColorOutput` / `HistoryOutput` | next ping-pong history write target | `RGBA16F` |
| OpenXR presentation | caller-owned swapchain view, after SGSR2 | caller format; outside the algorithm |

The code is redistributed under the BSD 3-Clause license in `LICENSE`.
