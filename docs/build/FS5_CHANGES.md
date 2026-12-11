# fs5 — v0.1.9-fs5 changes (launch flow restored; menu mystery solved)

## The verdict on the menu, with evidence

The full sibling-app engine.log (uploaded by the user, session of Dec 10)
settled a question three forks had been guessing at:

```
[1.3098] Can't find module - sourcevr.so
[1.3098] AppFramework : Unable to load module sourcevr.so!
```

**This Android engine build has no in-engine main menu.** The SourceVR menu
module (`sourcevr.so`, the thing `vr_mainmenu` gates) is not shipped — not in
the sibling app, not in ours (both APKs ship `libvrxr.so`/`libopenxr_loader.so`
but no `libsourcevr.so`). The sibling's engine always boots with `+map` on the
command line; its "menu" is its own **native launcher UI** (the
`basemodui_*` texture probes in its log are that UI loading console skins —
missing, benign).

Fork history against that fact:

| Fork | Launch change | Result |
| --- | --- | --- |
| fs1 (baseline) | Play → latest save via `+map`; New → chapter 1 | **works** |
| fs2 | removed the `+map` default, removed continue→load remap | **black screen** (bare boot renders nothing) |
| fs3/fs4 | `vr_mainmenu 1` + backdrop | inert convar — module absent; changed nothing |
| **fs5** | **fs1 launch flow, byte-identical** + fs4 perf | intended |

## What fs5 changes

Built from the fs1 full decode (so fs2's launch-hunk edits simply aren't
present — no risky label renumbering reverts), plus fs4's four proven-valid
smali hunks:

- `LaunchArguments.smali`: **untouched** → byte-identical to fs1 (verified).
- `LauncherActivity.smali`: only the autoexposure-checkbox default-off hunk
  (adjacency-valid; semantic diff vs fs1 = those const lines only, verified).
- `RuntimeAssets.smali`: cfg block = `mat_queue_mode 0`, `mat_vsync 1`,
  shader-cache persist/autoload, async sound + model loads — **no
  `vr_mainmenu` lines at all**; autoexposure default off; light-flicker
  softener `0.25 → 0.05`; flavor echo `version=0.1.9-fs5 code=15`.
- `runtime.zip`: fs1 base, single changed entry
  (`cfg/android_first_run.cfg`), 196 entries preserved, pin + manifest
  regenerated; `vr_mainmenu 0` line dropped, fs2's `r_threaded_*` lines never
  present (fs1 base).

Verification (`scripts/verify_fs5.py`, run against the **signed** APK):
move-result adjacency over both patched classes; `LaunchArguments` byte
identity with fs1; LauncherActivity semantic diff limited to the autoexposure
consts; runtime pin match; 196-entry identity; classes2-5 byte-identical to
fs1; badging `versionCode 15 / 0.1.9-fs5`.

## Signing: new key (one-time uninstall)

The original fs1-lineage keystore was lost in a sandbox recycle (it was never
committed — the repo is public). fs5 is signed with a **new key**
(cert SHA-256 `efc4f5011a620b6f0b3dea4ef31db2ed24f0c3d011b514abd2b9d7756c8e67e1`,
keystore file `ggpg0-fs5.keystore`, alias `ggpg0`, storepass `ggpg0-portal2-fs5`).
Android refuses to update across different signatures → one-time uninstall
required. Saves are app-scoped (`getExternalFilesDir`), so the release notes
walk through **Tools → "Back up saves"** → uninstall → install → restore.
Game content in shared `/storage/emulated/0/srceng` is unaffected.

## Debugging posture going forward

The launcher already ships a log path: **Settings & tools → "Send logs"**
packages the engine log for sharing (`lambda$sendLogs$12/13`,
`Storage.exportSaves` for saves is the adjacent item). No new smali was added
for this — use it after a session in *our* app. The two logs the user sent
from the shared `/sdcard/srceng` folder were both the sibling app's sessions;
both apps write the same path.
