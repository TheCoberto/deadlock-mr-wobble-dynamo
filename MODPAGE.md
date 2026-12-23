# Bassline – a Dynamo skin

Turn Dynamo into **Bassline**: a chunky, round orange tracksuit with white arm
and leg stripes, white gloves and boots with mint tips, and a purple full-head
mask with a glowing magenta neon glyph.

**Status: beta.** Same height as Dynamo, using Dynamo's own animations and
abilities. Some clipping during extreme poses is possible.

## Install

First unzip the download. Then pick one of these two ways.

### Option 1: Deadlock Mod Manager (easiest)

1. Close Deadlock.
2. In Deadlock Mod Manager, add a local mod and pick `bassline_dynamo.vpk`.
3. Enable it, then start the game.

### Option 2: Manual install

1. Close Deadlock.
2. Open the game folder: in Steam, right-click Deadlock, then
   **Manage → Browse local files**.
3. Go to `game\citadel\addons\`. Create the `addons` folder if it isn't there.
4. Copy `bassline_dynamo.vpk` into it and rename it to a slot no other mod is
   using, such as `pak07_dir.vpk`.
5. Open `game\citadel\gameinfo.gi` in Notepad. In the `SearchPaths` section,
   make sure this line is there, above the other `Game` lines:

   ```
   Game				citadel/addons
   ```

   If it's already there (mod managers add it), leave the file alone.
6. Start the game and pick Dynamo.

## Uninstall

Disable it in your mod manager, or delete the `pakNN_dir.vpk` file you added.

## Notes

- Cosmetic only: it changes how Dynamo looks to you, not to other players.
- Conflicts with any other mod that replaces Dynamo's model.
- Game updates can break model mods; re-download after a major patch.

Original character design by the mod's creator. Fan-made; not affiliated
with or endorsed by Valve. Use mods at your own discretion.
