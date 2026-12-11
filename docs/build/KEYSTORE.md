# Release signing keys

## Current: `ggpg0-fs9.keystore` (since v0.1.9-fs9)

- The fs5 keystore was lost in a **build-server recycle** (again — see
  history below), so fs9+ is signed with a NEW key. Coming from fs1–fs8:
  **one-time uninstall** before installing fs9 (copy `/sdcard/srceng/` aside
  first if cautious; saves/shader cache live there and normally survive).
- Alias: `ggpg0`; store/key password: `ggpg0-portal2-fs9`; RSA-2048,
  SHA384withRSA, validity 10950 days.
- The keystore IS committed to this repo at `docs/build/ggpg0-fs9.keystore`
  AND attached to every release from fs9 on, so a sandbox recycle can never
  lose it again.
- Sign with: `apksigner sign --ks ggpg0-fs9.keystore --ks-key-alias ggpg0
  --v1 --v2 (no v3)` — see `scripts/build_fs9.py`.

## History

- `ggpg0-fs5.keystore` (v0.1.9-fs5 … fs8, cert SHA-256
  `efc4f5011a620b6f0b3dea4ef31db2ed24f0c3d011b514abd2b9d7756c8e67e1`):
  **LOST** in the 2026-12-11 sandbox recycle — never committed, never
  uploaded. fs9 supersedes it. Lesson applied: the fs9 key is stored in
  three places (repo, release asset, delivery bundle).
- The original fs1-lineage keystore was also lost to an earlier recycle
  (never committed); fs5 introduced the fs5 key for the same reason.
