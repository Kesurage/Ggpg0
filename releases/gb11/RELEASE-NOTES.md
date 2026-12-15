# gb11 — back to the gb8 engine, for real this time

You said it plainly: **gb7/gb8's engine was the good one.** Only the player
model was broken (plus mod issues). gb9/gb10 replaced that engine with a
different one entirely (the SourceVRPort/flat-screen stack) — that's where
the no-main-menu, no-game-UI, broken light/shadow/shader, broken textures,
lag, broken menu animations/sounds and environment-audio problems all come
from. gb10 fixed launcher details of the wrong engine; it could never fix
this. Sorry for the two wasted builds — the log data I had made the fs
engine look equivalent; it isn't, and your device is the oracle that counts.

## What gb11 is

**The gb8 app rebuilt exactly:**

- all **35 native libraries byte-identical** to gb8's (FWGS/nillerusr
  Source-engine lineage + Goldberg emulator: `SteamAPI_InitFlat`,
  `GSE Saves`, the works) — verified by hash, every one
- **original classes.dex byte-identical** — the small nillerusr launcher
  (game picker, touch controls toggle, command args, update check)
- original `AndroidManifest.xml` (same activities/service), original
  `res/` (all languages, layouts), original `assets/extras_dir.vpk`
  (78 touch-UI materials) byte-identical
- only change: `versionCode 12`, `versionName 1.04-gb11` so Android
  accepts it as an update and you can tell it apart

Same package `com.valvesoftware.portal2g`, signed with the **same key as
gb9/gb10** (the device already accepted that key when you installed gb9),
so:

- **updating over gb9/gb10: installs in place, no uninstall**
- updating over an original-gb8 install (if you still have one somewhere):
  one-time uninstall needed (signature differs — gb8 was signed by the FWGS
  author's key, which nobody but them has)

Your game data is not at risk either way: this engine keeps saves and
config under `/sdcard/srceng/` (shared storage), not in app-private data —
that's also why your progress survived between gb7/gb8 installs. After
installing, point the launcher's game path at the same folder as before
(it remembers it in its own settings).

## What to expect

Everything gb8 did: main menu, game UI, correct lighting/shadows/shaders,
textures, menu animations and sounds, environment audio — that's all this
engine's own code, untouched. And the same two known gb8 bugs:

1. **Player model** — same bug as gb8. This engine build has no
   tracked-body/model-drawing subsystem at all (I verified: none of the
   PORTALVR/model-substitution code the fs engine has exists in these
   binaries — that code is *why* the fs engine had a working model).
2. **Mod issues** — same as gb8.

Both are engine-code problems. Fixing the player model inside this engine
means binary-patching `libclient.so`/`libstudiorender.so` of a build with
no source — doable in principle, but a real project (the fs line's model
system came from its own separate codebase, it can't be transplanted by
copying files). If you want that, tell me exactly what the player-model
bug looked like in gb8 (invisible player in portals? shadow only? arms?)
and what the mod issues were, and I'll take a proper look at patching
*this* engine instead.

## Verified before shipping

1. 35/35 libs byte-identical to gb8 (sha256, each file)
2. classes.dex byte-identical to gb8's original
3. extras_dir.vpk byte-identical (78 touch materials intact)
4. badging: `com.valvesoftware.portal2g` v12, arm64-v8a, launcher
   `me.nillerusr.LauncherActivity`
5. signature: gb9/gb10 key (`c16523a9…`) — in-place update over gb10
6. `apksigner verify` clean; re-decode smoke test: manifest, 35 libs,
   all 22 launcher strings present

APK SHA-256: `096e957cf30851722d91fc6536fdb2166689c76d570d8ec3f94548756ab68381`
Size: 42,762,188 bytes
