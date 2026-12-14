# gb10 — everything gb9 should have been

**What broke in gb9, and why:** your gb9 report said "everything broken except
the player model." The logs you sent proved the engine itself ran fine the
whole time — map loading, physics ticks, audio, the model. What actually broke
was one launcher decision:

## 1. The resolution bug (the "everything" bug)

gb9's launcher read a stored screen-height preference (inherited from gb8's
data: **695**) and passed `-w 1582 -h 695` to the engine. This fork's engine
needs an **exact** match against its display-mode list; 1582×695 isn't in it,
and the fallback is mode **0 = 640×280**. Your gb9 log:

```
CreateGameWindow( 1582, 695 ) -> mode now 640x280
```

Your old-app log (same engine, same binaries, works):

```
(no -w/-h passed at all) -> video mode 1594x700
```

At 640×280 the whole game renders into a quarter-resolution window and
stretches to fill the screen — so the menu, HUD, touch layout, lighting and
"physics feel" all look wrong at once. **That was the gb9 regression.** The
proof it's packaging, not the engine: the old app runs the *identical* 38
native libraries (byte-checked) and runs clean.

**gb10 fix:** the launcher no longer injects `-w`/`-h` at all — exactly like
the old app and gb8. The engine picks the native display mode itself
(1594×700-class on your device).

## 2. "Progress regression to 0"

Nothing was deleted. gb9 mounted a **fresh private save overlay** (new app
data area for the re-identified package). It found no saves there, so
"continue" started chapter 1 (`sp_a1_intro1`). Your gb8 saves live under the
old identity/paths; they were never touched. In gb10, once you save (or copy
saves in via "Restore a backup"), Continue picks up the latest save as before.
The engine's save path is the overlay:
`Android/data/com.valvesoftware.portal2g/files/user/portal2/save/`.
gb8-era saves (GSE/Steam-emu format under the shared root) are a different
format from this engine's saves — same as they were in the old app.

## 3. Blown-bright lighting

Pre-existing since fs11 (float lightmaps into an 8-bit scene target) — your
old-app log shows the same HDR path; it is **not** a gb9 regression and not
new in gb10. If it bothers you more than the dark-shadows look it replaced,
open the generated cfg at
`.../files/user/portal2/cfg/android_settings.cfg` and uncomment the line
`// mat_hdr_level 0`, then restart the app — that restores the fs7-era
non-float look. I left it commented rather than forcing it, because fs12's
shadow fix depends on the float path.

## 4. Removed

The fs13 on-screen frame-profiler line (`host_speeds 2`) — diagnostic
clutter on top of an already-broken-looking frame. `cl_showfps 2` (small
corner fps counter) stays.

## What gb10 is

gb9's full stack — the proven model-drawing engine (vrxr + openxr, float
lightmaps, exposure fix), package `com.valvesoftware.portal2g` — with the
launcher fixed to launch like gb8/old-app did. All 38 native libraries are
byte-identical to gb9; classes2–5 and all runtime assets byte-identical;
only the launcher dex changed (versionCode 11).

**Installs as an in-place update over gb9/gb8** (same key, same package) —
no uninstall, no data loss.

## Test on device

1. Update in place, launch, and **just look at the menu/first room**: it
   should render at full native resolution now, like gb8 did.
2. Continue/new game — physics, lighting, HUD, touch all at correct scale.
3. Player model should still be there (same engine as gb9).

If anything still looks off, send the log bundle as before — but this time
the log will show `video mode <your native res>` instead of 640x280, and
that's the line that confirms the fix.

APK SHA-256: `d6128e0ccf02b4a87bfd6ae50ae25d20aad020eab0fe6cbebfa9c963b83bc8f2`
