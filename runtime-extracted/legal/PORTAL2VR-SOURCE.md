# Portal 2 runtime source

The portal-gun payload is the **Vanilla, No Hands** download from
[PortalGun HD Remake (P2 Version)](https://gamebanana.com/mods/296896), file
ID 595304. The downloaded archive is pinned to SHA-256
`d749a9807f0750ffc3ea8cadcc7b6f3da8a0b71a39c888b1cb9baafe4ce7db54`.
Its embedded `portal2_dlc##/pak01_dir.vpk` is pinned to
`a06a4565a67d708fea4efad9eda1fb227d280021b382b9200f44fc973749ee5e`.

`scripts/prepare_portal2gun_assets.py` selects only the 20 portal-gun model and
material files, renames the optimized-model companions to Source's
`.dx90.vtx` runtime names, normalizes Android path separators/case, and drops
the finest stored mip from five 2048px textures so their existing 1024px mip
becomes the Quest top level. It explicitly excludes all five adjacent Chell
material/texture files in the VPK. Three small project-authored files provide a
retail-arm fail-soft mask, the Portal Pointer's neutral sprite wrapper, and a
runtime identity marker. The wrapper references Portal 2's own retail
`sprites/light_glow02` texture and adds the Sprite orientation/ignore-depth
state needed for a readable surface dot.

Portal 2 retail game content is still supplied by the player from Steam AppID
620; no Valve retail model or texture is copied into this layer.

At runtime, the Portal 2 client replaces the remake's attached, open-backed
`potatos_vmodel`/`potatos_wmodel` bodygroup with Valve's complete retail
`models/npcs/potatos/world_model/potatos_wmodel.mdl`. The replacement is
rigidly fitted to the live animated gun bone for both the view and world model,
including linked-portal ghost draws. It is enabled only after validating the
retail model's path, version, checksum, skeleton, sequence, texture table, and
companion files; otherwise the remake's embedded bodygroup remains visible.
This is a draw-time use of the player's mounted AppID 620 files and adds no
Valve asset bytes to the prepared layer.

Reproduce and audit the layer with:

```sh
python3 scripts/prepare_portal2gun_assets.py --archive /path/to/hdportalgun_-_vanilla_nohands_.7z
python3 scripts/audit_portal2gun_assets.py vr_assets/portal2vr
```
