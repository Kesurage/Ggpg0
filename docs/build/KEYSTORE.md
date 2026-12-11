# Release signing keys

## Current: `ggpg0-fs5.keystore` (since v0.1.9-fs5)

- The original fs1-lineage keystore was **lost in a build-server recycle** and
  had never been committed (this repo is public). fs5+ is signed with a new
  key; Android therefore requires a one-time **uninstall → install** when
  coming from fs1–fs4. See the v0.1.9-fs5 release notes (saves backup flow).
- Alias: `ggpg0`; store/key password: `ggpg0-portal2-fs5`; RSA-2048,
  validity 10950 days; cert SHA-256
  `efc4f5011a620b6f0b3dea4ef31db2ed24f0c3d011b514abd2b9d7756c8e67e1`.
- The keystore file itself is kept **out of this public repo**; it lives in
  the build sandbox and in the delivery bundle alongside each release
  (`download/ggpg0-release/`). **Back it up off-sandbox** — losing it again
  means another forced uninstall for users.
- Sign with: `apksigner sign --ks ggpg0-fs5.keystore --ks-key-alias ggpg0
  --v1 --v2 (no v3)` — see `scripts/patch_fs5.py` header and
  `docs/build/BUILDING.md`.
