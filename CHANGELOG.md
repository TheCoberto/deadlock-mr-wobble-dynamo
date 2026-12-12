# Changelog

## 0.11.1 – 2026-12-12 (testing)

- Belly wobble switched off again: it looked buggy in the walk cycle. The belly
  follows the spine, as in 0.10.1. Retrying the wobble is a TODO in the README.

## 0.11.0 – 2026-12-12 (testing)

- Belly wobble is back, Singularity-safe: Mr. Wobble has his own belly bone
  (`wobble_belly` + `wobble_belly_end`, parented to `spine_0`) that no Dynamo
  animation keys, simulated by the cloth chain in `build.ps1`. Checked: the
  bones are in the compiled skeleton, and replaying the Singularity clip in
  Blender leaves the belly intact.

## 0.10.1 – 2026-12-12 (testing)

- Fixed the belly melting into "slime" during Singularity. Dynamo's own
  Singularity animation (`ability_vacuum_*`) drags his belly bones away from
  his chest and apart from each other, which tore Bassline's belly whenever it
  was weighted to them. The belly now follows the spine only, and the belly
  cloth chain is off (`$useBellyCloth` in `build.ps1`). The trade-off is no
  belly wobble or belly-bump lunge.

## 0.10.0 – 2026-12-12 (testing)

- UI art: hero portraits (card, critical, gloat, small icon, vertical), a neon
  hero-page background and a "MR. WOBBLE" name graphic, replacing Dynamo's
  (`make_portraits.py` renders, `make_ui.ps1` finishes, `build.ps1` packs).
- Name: Dynamo is called "Mr. Wobble" in the game's hero-names text.
- Bulkier to match the art (girth 0.88, fatter arms and legs, smaller mask),
  white gloves with mint fingers, bigger cuffs.
- Stiffer belly cloth so it no longer smears during Singularity.

## 0.9.0 – 2026-12-11 (testing)

- Smooth plush belly: the dents where the torso shapes met are ironed out
  (volume-preserving smoothing), so the belly reads as one mass like the toy.
- Track stripes follow the surface round elbows and knees without kinks, and
  the leg stripe no longer smears onto the hip.
- Baked ambient occlusion (`bake_ao.py`, `bassline_ao.png`): soft shade under
  the collar, in the crotch, armpits and cuffs.
- Material matches Dynamo's own: status-effects proxy on (stealth, debuffs and
  the like now show on him), full outline, matte with no specular, and
  luminance-preserving tint.
- Size, belly cloth and weights are unchanged since the 0.8 fixes.

## 0.8.0 – 2026-12-09 (testing)

- Belly jiggle: the belly is weighted to Dynamo's belly bones, and
  `build.ps1` adds a cloth chain to the ModelDoc that simulates those bones
  (`belly_1` to `belly_end`), the same mechanism that swings Dynamo's bag.
  Tune it with the goal strength and damping values in `build.ps1`.
- Smoother elbows and knees: a wider hand-over between upper and lower limb
  bones, longer weight smoothing, and a denser suit mesh (46k triangles).
- Painted fabric detail: ribbed cuffs and collar, zip teeth and pull, stitched
  side seams, and fold creases inside the elbows and behind the knees.
- The sneaker no longer pokes through the trouser cuff when the knee bends:
  the lower trouser leg follows the shin rigidly and the ankle collar is lower.
- The 0.7.0 build is kept in `dist/old_v0.7.0/` for comparison.

## 0.7.0 – 2026-12-07 (testing)

- New model, rebuilt from scratch to match the reference art (`reference/`):
  one big hanging belly, chest resting on it, sloping shoulders, fat tapered
  arms and legs with cuffs, a collar, five-fingered gloves, chunky sneakers
  and a drum-shaped mask.
- The body is now modelled on Dynamo's own joints, so the hands sit on the
  hand bones (the gun should be in his hand) and the fingers follow Dynamo's
  finger animation.
- One painted 2048 px texture replaces the five flat colours: white track
  stripes on arms and legs, a zip, mint fingers and toes, dark soles, and the
  neon glyph (a Y in a shield frame) with its own glow map.
- New skin weights: the belly moves as one smooth mass and the legs swing
  under it. Fixes the torn and crumpled surface.
- Material: metalness is now 0 (it was being read from the colour texture).
- `make_bassline.py` replaces `make-concept.ps1` and `rig_bassline_in_blender.py`.

## 0.6.0 – 2026-12-03 (testing)

- Fixed: colours not showing (he rendered all white). Materials used
  `g_vColorTint`, which Deadlock's shader ignores; they now use per-layer
  settings (`TextureColor1`) with solid-colour textures and Deadlock's NPR
  hero lighting and outlines, like Dynamo's own materials. The glyph glows.
  Materials and textures now live in `addon/` in this repo.
- Fixed: lumpy "marshmallow" look. The orange parts are fused into one smooth
  surface in Blender before rigging.

## 0.5.0 – 2026-12-03

- Fixed: torn, jagged mesh when animating. Each body part is now weighted only
  to its own bones (torso to spine/pelvis, mask and glyph rigidly to the head,
  arms, legs, gloves and boots to their own limb bones).
- Look: flat-topped purple mask, white stripes down the legs, deeper orange.

## 0.4.0 – 2026-12-03

- Fixed: T-pose in game. The model was built from an old staging copy of
  Dynamo (`heroes_staging/prof_dynamo`) that has no link to the game's
  animation graph. It is now built from the live model
  (`heroes_wip/dynamo`), which links the AnimGraph2 graph and skeleton.
  Re-rigged to its 227-bone skeleton; Dynamo's coat meshes are removed.

## 0.3.0 – 2026-12-03

- New look to match the reference plush: chunky round body, black full-head
  mask with a magenta neon glyph (replaces the top hat), white arm stripes,
  mint tips on gloves and boots. New `mint` material.

## 0.2.0 – 2026-12-03

- Fixed: the replacement model contained only the mesh, so Dynamo had no
  animations, hitboxes or physics. The model is now built from Dynamo's own
  model setup with only the body swapped for Bassline.
- Added `build.ps1`: one command to compile, pack and (with `-Install`)
  install the mod.
- The VPK now contains only the model and the materials it uses.
- Fixed: the mesh compiled oversized, stretched and sunk into the floor. The
  rig now fits Dynamo's height and ground line, uses Dynamo's exact bone rest
  pose, and compiles at the right scale. Compiled body: 3.34 × 2.32 × 0.9 m,
  feet at ground level (Dynamo: 2.32 m tall).

## 0.1.0 – 2026-12-03

- First rigged build of the Bassline concept, weighted to Dynamo's skeleton.
