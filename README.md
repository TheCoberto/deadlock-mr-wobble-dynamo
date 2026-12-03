# Bassline Dynamo

An original, dubstep-inspired character concept for a cosmetic Dynamo replacement.
The design is a chunky sound-system operator with a speaker chest, headphones,
dark armor, and neon equalizer accents.

## Status

This repository contains an original 3D concept and a Blender rigging script,
not an installable Deadlock mod. `rig_bassline_in_blender.py` fits the OBJ to a
local Dynamo reference skeleton and exports a rigged FBX for ModelDoc. The
reference model and generated FBX/Blend files stay outside this repository.
The result has not been compiled or tested in-game. It does not include game
assets, music, or character assets from other creators.

## Generate the concept

Run in PowerShell from the repository root:

```powershell
.\make-concept.ps1
```

The generated `concept\bassline.obj` and `concept\bassline.mtl` are also included
in the repository. Import the OBJ into Blender, keeping the MTL beside it to see the material colors.

After installing the community SDK and exporting the Dynamo reference GLB with
Source 2 Viewer, run the Blender rigging script from Blender's Python Console:

```python
exec(compile(open(r"C:\Repos\Mods\Deadlock\deadlock-mr-wobble-dynamo\rig_bassline_in_blender.py", encoding="utf-8").read(), "rig_bassline_in_blender.py", "exec"))
```

The script saves `bassline_dynamo.blend` and `bassline_dynamo.fbx` under
`C:\Repos\Mods\Deadlock\tools\bassline-dynamo`. Open the FBX in ModelDoc to
finish the Source 2 model definition and compile it for the game.
Coordinates are a design reference, not verified Deadlock model units.

## Remaining work

1. Inspect Dynamo's model and skeleton using
   [Source 2 Viewer](https://github.com/ValveResourceFormat/ValveResourceFormat).
2. Refine the concept mesh, fit it to Dynamo, and skin it to his skeleton in
   Blender. Check animations, hands, weapon attachments, and clipping.
3. Use current [Deadlock community modding tools](https://deadlockmodding.pages.dev/modding-tools/csdk-13)
   to compile and package the replacement, then test it in-game.

Use cosmetic mods at your own discretion: game updates and online rules may
change. Do not redistribute Valve's assets or third-party music without the
appropriate rights.
