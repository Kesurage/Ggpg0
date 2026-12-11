# portal2-recomp — evaluation for this project (asked: "merge or make it better")

Reference: [yoshisuga/portal2-recomp](https://github.com/yoshisuga/portal2-recomp)
(fork of `kanapitsas/source-recomp`, GPLv3 code, Valve material excluded),
checked 2026-12-11.

## What it is

A **static recompilation** of Portal 2 — not the Android port, but Valve's
actual **Linux x86 (i386) engine binaries** — into native ARM64 for Apple
silicon. Pipeline: load the 31 i386 ELF modules from Linux depot 661 at fixed
guest addresses, disassemble every known function, lift ~125,000 functions /
~15M instructions to ~320 C files, compile for ARM64, and run them on a
`runtime/` layer that provides guest memory, threads, TLS, futexes and
bridged imports (libc, pthreads, SDL2, OpenAL, Fontconfig/FreeType, Steam).
Graphics go through Valve's own togl (D3D9→GL) layer into a **patched gl4es**
(GL 2.1 → GLES 3, with shader rewrites for sRGB, texture borders, vertex
color swizzling). No emulator, no Rosetta.

Result: full-fat **PC Portal 2** — 235–280 fps on M3 Pro, 60 fps + 4×MSAA on
iPhone 15 Pro Max — with the **real PC main menu**, co-op included on macOS.
Bring-your-own-game: the data folder (Windows install works) plus the Linux
binaries via `download_depot 620 661`.

## Can we merge it into the APK? No.

- **Target platforms are macOS/iOS only.** No Android target, none planned.
  The runtime bridges Mach-O loading, UIKit (the iPhone touch overlay:
  virtual stick, look-drag, jump/crouch/use/pause buttons, portals fired by
  tapping the *back* of the phone via accelerometer+gyro), and Apple GPU
  assumptions. None of that survives a port into an Android APK rebuild.
- **It is a from-scratch second engine**, not a patch set: there is no shared
  code surface with the Android "console" engine our APK ships
  (`libengine.so` + siblings). "Merging" would mean replacing the entire
  engine — a separate project, not a fork step.
- **It needs the PC binaries** (depot 661) at fixed addresses; our game files
  are the Android console content under `/sdcard/srceng`. Content differs;
  the recomp wouldn't load it.
- Build inputs I don't have (depot 661 binaries) and licensing boundaries
  (output "contains Valve's game" — personal use only) make redistribution a
  non-starter.

## Why its menu works and ours "doesn't" — the useful lesson

portal2-recomp's menu works precisely because it recompiles the **PC**
engine, which ships the real main menu (GameUI + scheme files + platform
VPKs). Our Android engine family never shipped an in-engine menu: its
launcher UI *is* the menu (see [FS5_CHANGES.md](FS5_CHANGES.md) — sibling log
shows `Can't find module - sourcevr.so`, `libGameUI.so` present but the
SourceVR/menu path absent). This is the root cause fs2→fs4 had been poking
at; no amount of convar surgery produces a menu that was compiled out.

## What IS worth stealing

- Their **gl4es shader rewrite notes** (sRGB handling, texture borders,
  vertex-color swizzling) are directly relevant to our Mali-G57 GLES 3.2
  pipeline if we ever chase rendering correctness bugs.
- Their `docs/fast-path.md` / `docs/gl-audit.md` methodology (auditing which
  GL calls the engine actually makes, then fast-pathing them) maps cleanly
  onto profiling our `libtogl.so`/`libshaderapidx9.so` on Android.
- The overall idea — if this project ever wants *more engine than Valve
  shipped on Android*, recompiling the PC Linux binaries (for Android/ARM64
  this time) is the proven route, but it is a ground-up project with real
  legal care needed around the output.

## Bottom line

Not mergeable — different engine, different OS, different content, and
Apple-only. fs5 is the right fix for this fork: restore the launch flow that
worked (Play = latest save), keep the perf profile, and treat the launcher as
what it is — the menu.
