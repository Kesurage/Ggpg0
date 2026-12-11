# fs4 — v0.1.9-fs4 changes (fs3 crash fixed)

fs3 was withdrawn: it shipped **invalid bytecode** that crashed the launcher
before the engine started. The user's symptom was decisive: the uploaded
engine.log was byte-identical to the previous session's (still the *sibling*
app's log from Dec 10 22:11) — fs3's engine never ran, so it never wrote a log.

## What was wrong in fs3 (both found by re-decoding the shipped fs3 APK)

1. **Fatal — invalid bytecode in both auto-exposure patches.** The patch
   inserted `const/4 v2, 0x1` *between* an `invoke-interface` and its
   `move-result`. Dalvik requires `move-result` to immediately follow its
   invoke; the method (and with it the class) fails ART verification at load,
   so `LauncherActivity`/`RuntimeAssets` could not run. The crash happened
   during launcher startup, before `SDL_main` — hence no fresh engine.log.
2. **Latent — malformed placeholder VTFs.** The 46 placeholder textures
   declared VTF "version 7.80 / headerSize 16 / width 0": the VTF version
   field is `uint32[2]`, but the generator packed it as `uint16[2]` (the same
   struct mistake the fs3 analysis made when reading a real VTF, which is
   actually VTF 7.1, headerSize 64). Every placeholder would have been
   rejected. fs4 drops them entirely: they were over-engineering. The engine
   merely probes those console-edition UI textures, logs "couldn't find", and
   continues — proven benign by the sibling app's working menu (same probes,
   same missing assets).

## fs4 = fs3's intent, valid and minimal

- Same smali changes, correct ordering (`const/4 v2, 0x0` *before* the
  invoke; the `0x1` restore moved *after* `move-result`), verified by a new
  bytecode-adjacency checker (`scripts/verify_fs4.py`).
- `runtime.zip` rebuilt from the **fs2 base** with exactly one changed entry
  (`cfg/android_first_run.cfg`): 196 entries, same names/order/metadata, hash
  pin (`assets/runtime.sha256`) and `.identity` semantics untouched, no new
  files for the extractor to trip on. `runtime-manifest.json` (a separate APK
  asset; build-audit only, nothing in smali reads it) updated for the cfg.
- Everything fs3 intended is kept: `vr_mainmenu 1` +
  `vr_mainmenu_backdrop sp_a1_intro1` (SourceVR menu with LIVEFIX9 backdrop:
  New Game / Continue / Save / Load / chapters), `mat_queue_mode 0`,
  `mat_vsync 1`, auto-exposure default OFF (cfg + checkbox), fs2's kept wins
  (GL shader cache persist/autoload, async sound, async model loads).
- versionCode 14 / versionName 0.1.9-fs4; signed with the fs1-lineage key
  (cert SHA-256 `5a0f788a…214f9`) → installs as an in-place update over both
  fs1 and fs3.

## How the two fs3 bugs got past fs3's own checks

fs3's verification decoded the APK and grepped the patched regions for the
*presence* of the right constants — it validated content, not instruction
adjacency. The decode-then-grep step also can't run the class. The fs4
battery adds:
- a smali-level **move-result adjacency check** across both patched classes
  (with the correct legal predecessors: any `invoke-*` or
  `filled-new-array`),
- zip CRC + entry-set identity vs the fs2 base,
- cfg line-level assertions inside the rebuilt runtime.zip,
- hash-pin equality (`assets/runtime.sha256` vs the zip actually shipped).

## Process note

The `patch_fsN.py` scripts build each fork from the *previous* APK's decode
tree (fs2 → fs3 → fs4), not from a canonical source. That is how the invalid
fs3 ordering survived into the tree: it was written once, then inherited.
From fs4 on, `verify_fsN.py` runs against the **signed** APK before release.
