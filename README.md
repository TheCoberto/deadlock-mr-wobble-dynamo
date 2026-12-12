# Bassline Dynamo

A cosmetic Deadlock mod that replaces Dynamo's model with **Bassline**, an
original character: a round orange tracksuit, white gloves and boots with mint
tips, and a purple full-head mask with a magenta neon glyph.

Status: **beta**, see [CHANGELOG.md](CHANGELOG.md). Player-facing install
notes are in [MODPAGE.md](MODPAGE.md).

## How it works

The game loads Dynamo from `models/heroes_wip/dynamo/dynamo.vmdl`. The mod
ships a compiled model at that path. `build.ps1` builds it from the live Dynamo
ModelDoc (decompiled) with two changes: the `body` meshes and their LODs point at the Bassline
FBX, and the `clothes` (coat) meshes are removed. Everything else stays Dynamo's:
the AnimGraph2 animation graph and `dynamo.vnmskel` skeleton, hitboxes, physics
and attachments. The Bassline mesh is
weighted to Dynamo's skeleton; the FBX carries all 227 of its bones.

## Repository layout

| Path | What |
| --- | --- |
| `reference/` | The reference art (plush photo, character drawings) and old in-game screenshots |
| `make_bassline.py` | Blender script: models Bassline on Dynamo's joints, paints the texture, weights him; saves the `.blend` and `.fbx` |
| `addon/` | The material (`bassline.vmat`) and its painted textures, copied into the CSDK addon by `build.ps1` |
| `make-concept.ps1`, `concept/`, `rig_bassline_in_blender.py` | The pre-0.7 pipeline. No longer used; safe to delete |
| `build.ps1` | Generates the ModelDoc, compiles, packs `dist/bassline_dynamo.vpk`, optionally installs |
| `MODPAGE.md` | Description and install steps for a mod page or website |
| `CHANGELOG.md` | Version history |

## Getting Blender's FBX into Source 2 at the right size

Three things in the pipeline are easy to get wrong; each one distorts or
rescales the compiled mesh:

1. **Size.** `make_bassline.py` builds the mesh around Dynamo's rest-pose
   joints, in metres. The compiled body is 2.48 m tall (Dynamo: 2.45 m).
2. **Units.** Blender writes metres; the Source 2 compiler reads FBX numbers as
   inches. `build.ps1` sets `import_scale = 39.370079` on the body mesh.
3. **Bind pose.** Every bone's rest pose is set from Dynamo's GLB. Skin-bound
   bones are pre-rotated +90° about their X axis, because the compiler reads
   Blender's FBX bind pose rotated −90°. Without this, the mesh is re-posed
   and stretched.

To check a build, export the compiled model with Source 2 Viewer
(`--gltf_export_format glb`) and compare the body's bounds with Dynamo's.

## Build requirements

These live in `..\tools` (outside the repo, never committed: they contain
Valve files):

- `Reduced_CSDK_13`: the community Source 2 SDK, with the `bassline_dynamo`
  addon (its materials come from `addon/` in this repo).
- `source2viewer`: Source 2 Viewer CLI.
- `dynamo-wip-reference`: the live Dynamo model (`models/heroes_wip/dynamo/dynamo.vmdl_c`
  from `game\citadel\pak01_dir.vpk`), decompiled with Source 2 Viewer (`-d`) to
  `dynamo.vmdl` plus its `.dmx` files, and exported as `dynamo.glb`
  (`--gltf_export_format glb`) for the Blender script.
- Blender 4.5, only to rebuild the mesh or texture. Headless (about 2 minutes):
  `blender -b --factory-startup --python make_bassline.py`. With
  the Microsoft Store version, use `blender-launcher.exe` from
  `%LOCALAPPDATA%\Microsoft\WindowsApps`; it shows no console output, so check
  that the `.fbx` in `..\tools\bassline-dynamo` has a new timestamp.

## Build

```powershell
# Only if the shape, colours or weights changed (edit make_bassline.py first):
blender-launcher -b --factory-startup --python make_bassline.py
.\build.ps1                 # builds dist\bassline_dynamo.vpk
.\build.ps1 -Install        # also installs it (close Deadlock first)
```

`-Install` overwrites the Deadlock Mod Manager entry *Bassline - a Dynamo skin* and that mod's VPK in the game's `addons` folder, backing both up to
`dist\backup_*`. The VPK's name is read from the mod manager's `.dmm.json`
each time, because the manager moves mods between `pakNN` slots. Change
`-GameDir` or `-ModManagerId` if your setup differs. The mod must also be
enabled in the mod manager, with any other Dynamo model mod disabled.

## Known issues

- The texture has no normal map; shading comes from the game's toon lighting
  and the baked ambient occlusion.
- The belly does not use Dynamo's belly bones: his Singularity animation drags
  them apart and tore the belly into "slime".

## TODO

- Belly wobble. 0.11.0 added Mr. Wobble's own `wobble_belly` bone driven by a
  cloth chain; it survived the Singularity but looked buggy while walking, so
  it is switched off (`USE_WOBBLE` in `make_bassline.py`, `$useBellyCloth` in
  `build.ps1`). To retry: softer weighting (less than 0.85 of the belly on the
  bone), higher goal strength and damping, or a shorter tip, then check the
  walk cycle in game.

## Releasing

Attach `dist\bassline_dynamo.vpk` to a release or upload it with
`MODPAGE.md` as the description. Don't redistribute Valve's assets or
third-party music. Use cosmetic mods at your own discretion: game updates and
online rules may change.
