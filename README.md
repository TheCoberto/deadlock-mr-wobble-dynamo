# Bassline Dynamo

An original, dubstep-inspired character concept for a cosmetic Dynamo replacement.
The design is a chunky sound-system operator with a speaker chest, headphones,
dark armor, and neon equalizer accents.

## Status

This repository contains an **unrigged 3D concept**, not an installable Deadlock
mod. The model has not been fitted to Dynamo's skeleton or tested in-game. It
does not include game assets, music, or character assets from other creators.

## Generate the concept

Run in PowerShell from the repository root:

```powershell
.\make-concept.ps1
```

The generated `concept\bassline.obj` and `concept\bassline.mtl` are also included
in the repository. Import the OBJ into Blender, keeping the MTL beside it to see the material colors.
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
