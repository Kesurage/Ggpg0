# Portal 2 Bink playback and FFmpeg provenance

## Scope

The Android Portal 2 target uses FFmpeg only to demux and decode the user's
installed Portal 2 `.bik` files. The decoder is not built, linked, staged, or
loaded for Half-Life 2, Episode One, Episode Two, Portal 1, desktop builds, or
dedicated servers.

The SourceVRPort decoder, audio bridge, reliable movie protocol, and VR
presentation are original code in:

- `video/video_bink/bink_material.cpp` and `.h`: timestamped picture decode,
  seek/loop/pause, RGB procedural-material upload, Bink audio decode/resample,
  and a bounded real-time PCM ring;
- `video/video_bink/bink_video.cpp`: the Portal 2 Bink subsystem and its
  fixed-slot AAudio mixer registry;
- `game/client/portal2/portal2_movie_fallback.cpp`: grouped in-world
  `vgui_movie_display` consumption and the VR-safe `logic_playmovie` viewport
  presentation. Its small world-screen pause/no-audio policy is directly
  adapted from the exact P2ASW origin recorded below;
- `game/server/portal2/logic_playmovie.cpp` and `.h`: reliable server-owned
  play/fade/skip/completion transport; and
- `engine/audio/snd_dev_aaudio.cpp`: a Portal-2-only, allocation-free additive
  mix call after the normal engine output is produced.

The public Portal 2 repositories supplied entity/network contracts and the
world-screen lifecycle policy, not codec code. P2ASW commit
`42916df337a9aa74b07ad713652772d05660905e`, original path
`src/game/client/vgui_movie_display.cpp`, blob
`5e5de4e22d080c36bc27dfbfe7fa4f163c39213f`, is the exact source of the
pause-on-engine/console and silent-world-display behavior. Its original Valve
notice is retained in the adapted client file. The proprietary desktop `IBik`
renderer, frame-one restart, and sound-takeover code were not copied.
[Gistix/portal2vr](https://github.com/Gistix/portal2vr/)
was consulted only for VR presentation behavior: full-screen movies must be a
stable head-relative layer instead of a monoscopic draw into one eye. No
Portal2VR binary, retail media, or codec implementation is included here.

## Official source and license posture

- Project: [FFmpeg](https://ffmpeg.org/)
- Release: `7.1.5`
- Official archive:
  `https://ffmpeg.org/releases/ffmpeg-7.1.5.tar.xz`
- Archive SHA-256:
  `de668509caf9e35e3cd162473441fdb29538c6d96ed080292b3cf9e6fc5d558f`
- License posture: LGPL, dynamically linked. The build explicitly disables
  GPL, version-3-only, and nonfree components.

`quest/build_portal2_ffmpeg.sh` downloads only that URL, rejects any different
hash, performs the minimal build, and publishes it only after checking enabled
components, AArch64 headers, unversioned SONAMEs, dependency closure, and every
PT_LOAD alignment. The Portal 2 asset stage includes the exact source archive,
`COPYING.LGPLv2.1`, FFmpeg's license summary, the full configure log, generated
configuration headers, library/source hashes, compiler/NDK manifest, and a copy
of the build script.

The enabled media surface is deliberately small:

- libraries: `avformat`, `avcodec`, `avutil`, `swscale`, `swresample`;
- demuxer: `bink`;
- decoders: `bink`, `binkaudio_dct`, `binkaudio_rdft`;
- protocol: local `file`; and
- no programs, network, devices, filters, post-processing, encoders, muxers,
  GPL, version-3-only, or nonfree components.

The canonical configuration is encoded in the build script. Its material
flags are:

```text
--target-os=android --arch=aarch64 --cpu=armv8-a
--enable-cross-compile --disable-everything
--disable-programs --disable-doc --disable-network --disable-autodetect
--enable-avcodec --enable-avformat --enable-avutil
--enable-swscale --enable-swresample
--disable-avdevice --disable-avfilter --disable-postproc
--enable-demuxer=bink
--enable-decoder=bink,binkaudio_dct,binkaudio_rdft
--enable-protocol=file --enable-shared --disable-static --enable-pic
--disable-symver --disable-stripping --enable-small
--disable-gpl --disable-version3 --disable-nonfree
--extra-cflags=-fPIC,-O2,-g
--extra-ldflags=-Wl,-z,max-page-size=16384
```

The script passes the final two multiword values with shell quoting; commas in
the display above make their token boundaries unambiguous. The actual command,
including tool paths, is retained in the staged `ffmpeg-config.log`.

## Decoder and presentation behavior

Picture timing comes from stream/frame timestamps rather than assuming a fixed
map tick. Decode runs on the client main thread; FFmpeg state and GPU texture
uploads never enter the real-time audio callback. Late pictures are bounded to
64 catch-up frames per update, provably stale pictures may be discarded, and
the closest due frame is still uploaded. Seek and loop flush both codec paths,
discard keyframe/audio preroll before the requested timestamp, and reset the
playback clock.

`vgui_movie_display` panels with the same non-empty group share one silent
decoder, clock, and procedural material. `NO_AUDIO` is confined to this
in-world material path; full-screen `logic_playmovie` keeps its decoded audio.
The shared world channel pauses while the engine is paused or its console is
visible, then resumes from the preserved FFmpeg timestamp rather than copying
the upstream frame-one restart. The group key intentionally does
not contain each entity's movie field: retail forced slaves carry only the
directory placeholder `media/`, while the concrete non-slave master publishes
and replaces the group's movie. Replacement swaps the material in the existing
channel so every tile retains its reference and texture ID. Only the non-slave
playback owner can change looping or restart the channel. Empty groups stay
per-entity. Enable state, group-master restart serials, forced-slave behavior,
looping, stretch/letterbox behavior, and custom UVs are read from the imported
network contract. A text/status panel remains only as an explicit fail-closed
path when no group master has yet published or a concrete file cannot decode.

The server entity also re-arms its one-shot owner-and-child full transmit after
save restore, and `TakeOverAsMaster` enables a disabled display before
publishing the replicated master-election serial. Those two behaviors are the
bounded P2ASW adaptations recorded exactly in
`PORTAL2_SOURCE_PROVENANCE.md`; the local FFmpeg channel and network protocol
remain unchanged.

`logic_playmovie` is server-owned. Reliable messages carry entity and playback
serials; the server waits for the intended connected clients, validates
completion/skip acknowledgements, rejects skip when the map disallows it,
removes disconnected recipients, saves pending state, and resends after
restore. Fade-all remains authoritative and bounded. The client panel is
parented to the ordinary viewport, so SourceVR's existing VGUI-to-VR HUD path
presents it as a stable head-relative quad.

Full-screen movie audio is decoded and resampled on the main thread to the
actual AAudio output rate. Valve's authored 5.1 Binks expose one synchronized
program as four audio
streams with a `2 + 1 + 1 + 2` channel signature (front, center, LFE, rear).
That exact layout is decoded into four bounded stereo `int16` rings and
downmixed with fixed-point gains; the callback advances only the minimum frame
count available from every track, so the component streams cannot drift. Other
multi-stream layouts can be alternate programs and therefore use FFmpeg's best
stream rather than being combined blindly. Interlocked indices publish samples
to the callback. The callback performs only fixed-slot reads, saturating integer
addition, and interlocked publication: no allocation, lock, logging, FFmpeg
call, or mutable video diagnostic result occurs there. Stream close clears the
callback-ready flag before AAudio stops, and normal engine shutdown closes sound
before video app systems unload.

## Evidence and distribution boundary

### Single-player ending diagnostic (2026-08-26; final-APK validation open)

The movie panel now emits project-authored, bounded `P2MOVIE_START`, `PICTURE`,
`NATURAL_EOF`, `END` and `CLEAR` records. `portal2_movie_evidence.h` counts only
nonempty, nontransparent rectangle submissions with a valid decoded frame
number; repeated UI/eye paints do not add unique pictures. Counters saturate,
rewinds are recorded and progress logging is limited to four quarter crossings.
EOF is emitted before material destruction, only after `Update` terminates
successfully, the nonlooping material reports finished, and the real material
getters supply its final frame/clock. A separate server `P2MOVIE_ACK` follows
the existing serial/recipient/user/reason validation. Error-driven completion
continues to advance map I/O to avoid a campaign dead end, but cannot satisfy
the diagnostic. No decoder, audio callback or shared video-interface ABI changed.
This instrumentation and the private header are project-owned additions, not
P2GO/P2ASW imports; the existing panel's upstream notices/origins remain above.

The closed `finale-movie` / `finale-credits` campaign-runner probes activate only
the retail `ending_playmovie` input in `sp_a4_finale4`. They do not issue
`cl_finale_completed 1`, private movie acknowledgements, `creditsdone`, skips,
fades, `disconnect` or a forced menu map. The reducer binds records to the boot
PID, one entity/serial and one fresh persistence transaction. It requires
early-to-late submitted pictures, natural duration/EOF and matching server
acceptance before the authored credits start. The longer probe additionally
requires the 135.2-second credits boundary, fresh acknowledgement and queried
visible native root on the locally derived `background_menu` background. Its
`P2MENU_STATUS` field is read-only and Portal-2 guarded and must report
`panel=1 gameui=0`: the production native owner is visible and retail GameUI is
not competing behind it.
HUD/render prerequisites
are queried, not silently changed. Stereo readbacks use the normal `_rt_vgui`
world quad in both optical eyes; the ordinary identical-eye rejection stays.

Any selected finale-map scenario transactionally preserves the fixed
`SourceVRPort/user/portal2/sourcevr_portal2_sp_completion.vdf` and `.vdf.tmp`,
including malformed original bytes. The runner checks non-symlink parents and
regular-or-absent leaves/stale backups before mutation, registers all inverse
operations before renaming, and resets only test copies between scenarios.
It restores original inodes only after all package processes are confirmed
stopped; uncertain shutdown retains backups and reports recovery required.
Portal 1 and nonfinale Portal 2 plans do not inspect or change these files.

The native production observation harness passes 45,327 checks in optimized,
shipping-fast-math and ASan/UBSan configurations; all four old-target inverse
compiles reject its private header. Host Python suites pass 133 tests (67 runner,
66 harness),
including malformed/foreign/replayed/skip/error evidence and transactional
failure recovery. These are not on-device results. A picture record proves a
submitted draw, not correct GPU pixels; `audio_track=1` is metadata, not audible
or synchronized sound. Final-APK picture inspection, actual audio and sustained
movie/credits/device lifecycle remain open. Starting the authored ending is
explicitly **not** evidence of solving the finale or playing the whole campaign.

#### Mandatory presentation and map-shutdown ownership (2026-08-26)

Source tracing identified two settings/lifetime defects, not a measured
default-setting Quest failure. Both the movie panel and credits are viewport
children: `cl_drawhud=0` hid them, and `vr_hud_in_world=0` removed their eye quad.
The movie could finish invisibly; credits' paint-driven finish could stall.
The viewport also survives normal level shutdown, so the movie's destructor
alone did not release an active decoder, audio notification or modal input.

The project-owned `game/client/portal2/portal2_presentation.h` now distinguishes
an owned movie material/texture/serial and an active type-4 ending credit from
ordinary HUD. Guarded branches in `clientmode_shared.cpp` and
`client_virtualreality.cpp` retain the existing viewport and per-eye `_rt_vgui`
quad during those presentations. `hud_redraw.cpp` continues hiding ordinary
HUD panels if the HUD preference is off, without changing their active/input
state or the credits' lifetime. The credits query uses a constructor/destructor-
owned pointer, not a startup-time `FindElement` assertion or lazy rolling flag.
No preference is written; `r_drawvgui=0` remains a developer-wide kill switch.
No eye projection, portal recursion, renderer, input action or composition-layer
path is replaced. Normal non-presentation behavior is unchanged.

One target-private `Portal2LogicMovieLifetime` game system calls the actual
`ClearPlayback` during `LevelShutdownPreEntity`. It releases only its own modal
surface, texture, decoder and sound notification and resets serial/fade/draw
evidence. It sends no completion to a disappearing or restored entity. Repeated
shutdown and partially initialized playback are safe. This is a local fix,
not a newly copied upstream hunk; the P2ASW-origin panel notice remains intact.

`portal2_presentation_audit.py` compiles the exact production query, cleanup and
shutdown bodies against narrow host adapters: 957 checks pass in optimized,
fast-math and ASan/UBSan modes. Seventeen poison controls, inverse compilation
for all four old targets, and preprocessed dirty-tree token baselines for all
three shared visibility files pass. The existing credits audit separately
protects the shared credits baseline. Portal-2 ARM64 compile/link passes;
five-target and full-host results are recorded in the feature matrix. These
checks establish policy/lifetime semantics, not stereo pixels, audible audio,
device suspend behavior or campaign completion. Final-APK hidden-HUD movie,
credits, map-disconnect and save-restore checks remain open.

An AArch64 Quest-side FFmpeg 7.1.5 probe using the configuration above decoded
the installed `aperture_logo` fixture to 65 video frames. It decoded
`aperture_appear_horiz` to 169 video frames and 177 audio frames containing
339,840 samples. These are reproducibility counts, not redistributable test
fixtures: the `.bik` files remain in the user's Steam installation and are
never copied into this repository or the APK.

A read-only scan of all 117 mounted retail BSPs found 2,564 actual
`vgui_movie_display` entities. Of those, 2,415 are directory-only forced-slave
placeholders: 1,239 in `departure_signs` and 1,176 in `arrival_signs`. The
corresponding concrete masters are exactly 57 `@departure_video_master` and 57
`@arrival_video_master` entities. Both shipped `video_splitter.nut` variants
send `SetMovie` only to those two master names; they never set a movie on a
tile. `portal2_movie_fallback_audit.py --retail-root <install>` reproduces the
census and independently models placeholder-before-master ordering, shared
replacement identity, and slave loop isolation without copying any BSP or
script into the repository.

The generated FFmpeg libraries are checked for AArch64 and 16 KiB PT_LOAD
alignment. `libvideo_bink.so` is built by the engine's Android Waf posture and
checked by `quest/stage_jnilibs.sh` alongside the five decoder libraries before
the Portal 2 flavor is published. The generic APK dependency-closure audit then
proves that every DT_NEEDED edge resolves inside the APK or Android platform.

Retail media, maps, VPKs, models, sounds, and other copyrighted Portal 2 bytes
are outside this provenance and remain user-supplied. The static audit uses
source markers and negative controls; a release still requires an on-device
play/loop/seek/skip/fade/shutdown pass against the user's own installation.
