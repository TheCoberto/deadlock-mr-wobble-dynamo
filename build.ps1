<#
.SYNOPSIS
    Builds the Bassline Dynamo VPK, and optionally installs it.

.DESCRIPTION
    1. Copies the rigged FBX into the CSDK addon.
    2. Generates the replacement ModelDoc (models/heroes_wip/dynamo/dynamo.vmdl)
       from the decompiled Dynamo ModelDoc, swapping only the body mesh for the
       Bassline FBX. This keeps Dynamo's animations, hitboxes, physics and
       attachments. Valve's files are read from your local tools folder and are
       never stored in this repository.
    3. Compiles it with the CSDK resource compiler.
    4. Packs a clean VPK (model + used materials only) into dist/.
    5. With -Install, copies the VPK over the Deadlock Mod Manager entry and the
       game's active addon slot (backing up what was there).

.EXAMPLE
    .\build.ps1
    .\build.ps1 -Install
#>
param(
    [string]$Tools = (Join-Path $PSScriptRoot '..\tools'),
    [string]$GameDir = 'D:\SteamLibrary\steamapps\common\Deadlock',
    [string]$ModManagerId = 'local-c798fd93-d3b5-4c0f-9dc3-a138ea2e102f',
    [switch]$Install
)

$ErrorActionPreference = 'Stop'
$Tools = (Resolve-Path $Tools).Path
$csdk = Join-Path $Tools 'Reduced_CSDK_13'
$addon = Join-Path $csdk 'content\citadel_addons\bassline_dynamo'
$compiled = Join-Path $csdk 'game\citadel_addons\bassline_dynamo'
# The live Dynamo model (models/heroes_wip/dynamo/dynamo.vmdl_c), decompiled with Source 2 Viewer.
$reference = Join-Path $Tools 'dynamo-wip-reference'
$fbx = Join-Path $Tools 'bassline-dynamo\bassline_dynamo.fbx'
$s2v = Join-Path $Tools 'source2viewer\Source2Viewer-CLI.exe'
$dist = Join-Path $PSScriptRoot 'dist'
$usedMaterials = @('bassline')

foreach ($path in $csdk, $addon, $reference, $fbx, $s2v) {
    if (-not (Test-Path $path)) { throw "Missing: $path (see README, 'Build requirements')" }
}

Write-Host '1/5 Copying FBX'
Copy-Item $fbx (Join-Path $addon 'models\bassline_dynamo.fbx') -Force
# The material and its painted textures live in this repo (addon/). Clear out
# what earlier builds left behind so it is not packed.
foreach ($stale in (Join-Path $addon 'materials\bassline'), (Join-Path $compiled 'materials\bassline')) {
    if (Test-Path $stale) { Remove-Item $stale -Recurse -Force }
}
Copy-Item (Join-Path $PSScriptRoot 'addon\*') $addon -Recurse -Force

Write-Host '2/5 Generating replacement ModelDoc'
$vmdlDir = Join-Path $addon 'models\heroes_wip\dynamo'
New-Item -ItemType Directory -Force $vmdlDir | Out-Null
Get-ChildItem $reference -Filter *.dmx | Where-Object { -not (Test-Path (Join-Path $vmdlDir $_.Name)) } |
    Copy-Item -Destination $vmdlDir
$source = Get-Content (Join-Path $reference 'dynamo.vmdl') -Raw
# Body and its LODs -> the Bassline FBX. Blender writes metres; the compiler
# reads FBX numbers as inches, so scale by 39.37.
$bodyPattern = '"models/heroes_wip/dynamo/dynamo_body(_lod\d+)?\.dmx"'
if ($source -notmatch $bodyPattern) { throw 'Reference ModelDoc has no Dynamo body mesh' }
$source = [regex]::Replace($source, $bodyPattern,
    '"models/bassline_dynamo.fbx"' + "`r`n`t`t`t`t`t`timport_scale = 39.370079")
# Dynamo's coat ("clothes" meshes) is not part of Bassline: drop the meshes and their LOD references.
$source = [regex]::Replace($source,
    '\t*\{\s*_class = "RenderMeshFile"\s*name = "clothes[^"]*"\s*filename = "[^"]*"\s*children =\s*\[\s*\{[^{}]*\},\s*\]\s*\},\r?\n', '')
$source = [regex]::Replace($source, '\t*\{\s*mesh_name = "clothes[^"]*"\s*\},\r?\n', '')
if ($source -match 'name = "clothes') { throw 'Could not remove the clothes meshes' }
# Belly wobble: Mr. Wobble's own belly bone (wobble_belly, added by
# make_bassline.py, parented to spine_0) is simulated as a cloth chain, the
# same way Dynamo's bag swings. No animation keys it, so nothing (not even the
# Singularity, which drags Dynamo's own belly_* bones apart) can tear the belly;
# the simulation only sways it. Goal strength pulls it back to rest, damping
# settles it, stray_radius (inches) caps how far its tip may drift.
$bellyJoints = @(
    @('wobble_belly', '', 0.6, 0.25), @('wobble_belly_end', 'wobble_belly', 0.4, 0.2))
$jointText = foreach ($j in $bellyJoints) {
    $parent = if ($j[1]) { "joint_parent = `"$($j[1])`"" } else { '' }
@"
{
joint_name = "$($j[0])"
$parent
simulate = true
lock_translation = true
goal_strength = $($j[2].ToString('0.0##', [Globalization.CultureInfo]::InvariantCulture))
goal_damping = $($j[3].ToString('0.0##', [Globalization.CultureInfo]::InvariantCulture))
gravity_z = 0.0
twist_relax = 0.0
world_collision = false
world_friction = 0.0
ground_friction = 0.0
collision_radius = 0.0
stray_radius = 2.0
stray_radius_stretchiness = 0.0
friction = 0.0
extrude_sides = 4
extrude_radius = 5.0
extrude_twist = 0.0
bend_spring = 0.6
torsion_spring = 0.0
extra_iterations = 3
suspender = 0.0
},
"@
}
$bellyChain = "{`r`n_class = `"ClothChain`"`r`nname = `"belly`"`r`nroot_bone = `"wobble_belly`"`r`nchain =`r`n{`r`njoints =`r`n[`r`n$($jointText -join "`r`n")`r`n]`r`n}`r`n},`r`n"
$chainAnchor = '(?m)^(\t*)\{(\s*_class = "ClothChain"\s*name = "bag_main")'
# Off for now: the wobble looked buggy in the walk cycle (README, TODO). Set to
# $true together with USE_WOBBLE in make_bassline.py to bring it back.
$useBellyCloth = $false
if ($useBellyCloth) {
    if ($source -notmatch $chainAnchor) { throw 'Reference ModelDoc has no bag cloth chain to place the belly chain beside' }
    $source = [regex]::new($chainAnchor).Replace($source, { param($m) $bellyChain + $m.Groups[1].Value + '{' + $m.Groups[2].Value }, 1)
}
$vmdl = Join-Path $vmdlDir 'dynamo.vmdl'
[IO.File]::WriteAllText($vmdl, $source, [Text.UTF8Encoding]::new($true))

Write-Host '3/5 Compiling'
& (Join-Path $csdk 'game\bin\win64\resourcecompiler.exe') -nop4 -fshallow2 -game (Join-Path $csdk 'game\citadel') $vmdl |
    Where-Object { $_ -match 'ERROR|failed|compiled,' } | ForEach-Object { Write-Host "    $_" }
if ($LASTEXITCODE -ne 0) { throw "Resource compiler failed ($LASTEXITCODE)" }

# UI art from make_ui.ps1 (portraits, hero-page background, name). The compiler
# only builds a lone PNG or SVG when something uses it, so a throwaway
# stylesheet lists them all; the results are then renamed to the game's files.
$uiRoot = Join-Path $addon 'panorama\images\heroes'
$uiArt = @(Get-ChildItem $uiRoot -Recurse -File -Include *.png, *.svg -ErrorAction SilentlyContinue)
if ($uiArt) {
    $css = Join-Path $addon 'panorama\styles\mrwobble_ui.css'
    New-Item -ItemType Directory -Force (Split-Path $css) | Out-Null
    $rules = $uiArt | ForEach-Object -Begin { $i = 0 } -Process {
        $relative = $_.FullName.Substring($uiRoot.Length + 1).Replace('\', '/')
        ".ui$i { background-image: url(`"file://{images}/heroes/$relative`"); }"; $i++
    }
    Set-Content $css $rules -Encoding ascii
    & (Join-Path $csdk 'game\bin\win64\resourcecompiler.exe') -nop4 -game (Join-Path $csdk 'game\citadel') $css |
        Where-Object { $_ -match 'ERROR|failed|compiled,' } | ForEach-Object { Write-Host "    UI: $_" }
    if ($LASTEXITCODE -ne 0) { throw "Resource compiler failed on the UI art ($LASTEXITCODE)" }
}

Write-Host '4/5 Packing VPK'
$stage = Join-Path $env:TEMP "bassline_stage_$PID"
Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force (Join-Path $stage 'models\heroes_wip\dynamo') | Out-Null
Copy-Item (Join-Path $compiled 'models\heroes_wip\dynamo\dynamo.vmdl_c') (Join-Path $stage 'models\heroes_wip\dynamo')
foreach ($m in $usedMaterials) {
    Copy-Item (Join-Path $compiled "$m.vmat_c") $stage
    # Textures the compiler generates from a material's constant values (e.g. the outline mask).
    Get-ChildItem $compiled -Filter "${m}_vmat_g_*.vtex_c" | Copy-Item -Destination $stage
}
Copy-Item (Join-Path $compiled 'materials') $stage -Recurse
# UI art: Dynamo's images were made from PSDs (sumo_card_psd.vtex_c); ours
# compile from PNGs (sumo_card_png.vtex_c), so take the game's names.
$uiCompiled = Join-Path $compiled 'panorama\images\heroes'
foreach ($file in $uiArt) {
    $relative = Split-Path $file.FullName.Substring($uiRoot.Length + 1)
    $base = [IO.Path]::GetFileNameWithoutExtension($file.Name)
    $from, $to = if ($file.Extension -eq '.svg') { "$base.vsvg_c", "$base.vsvg_c" } else { "${base}_png.vtex_c", "${base}_psd.vtex_c" }
    $source = Join-Path (Join-Path $uiCompiled $relative) $from
    if (-not (Test-Path $source)) { throw "UI art did not compile: $source" }
    $folder = Join-Path (Join-Path $stage 'panorama\images\heroes') $relative
    New-Item -ItemType Directory -Force $folder | Out-Null
    Copy-Item $source (Join-Path $folder $to)
}
# Name: the game's own hero-names text with Dynamo renamed, so the scoreboard,
# kill feed and hero select say Mr. Wobble. Read fresh each build, so new heroes
# added by game updates keep their names.
$names = 'game\citadel\resource\localization\citadel_gc_hero_names\citadel_gc_hero_names_english.txt'
$text = [IO.File]::ReadAllText((Join-Path $GameDir $names))
$renamed = [regex]::Replace($text, '("(?:hero_dynamo(?:_search)?:n|Steam_RP_hero_dynamo)"\s+)"Dynamo"', '$1"Mr. Wobble"')
if ($renamed -eq $text) { throw "Could not find Dynamo's name in $names" }
$namesOut = Join-Path $stage ($names -replace '^game\\citadel\\', '')
New-Item -ItemType Directory -Force (Split-Path $namesOut) | Out-Null
[IO.File]::WriteAllText($namesOut, $renamed, [Text.UTF8Encoding]::new($false))
New-Item -ItemType Directory -Force $dist | Out-Null
$vpk = Join-Path $dist 'bassline_dynamo.vpk'
& $s2v -i $stage --vpk_create $vpk | Select-Object -Last 1
Remove-Item $stage -Recurse -Force
if (-not (Test-Path $vpk)) { throw 'VPK was not created' }
Write-Host "    $vpk ($([math]::Round((Get-Item $vpk).Length / 1MB, 2)) MB)"

if (-not $Install) { Write-Host '5/5 Skipped install (use -Install)'; return }

Write-Host '5/5 Installing'
if (Get-Process -Name deadlock, project8 -ErrorAction SilentlyContinue) { throw 'Close Deadlock before installing.' }
$backup = Join-Path $PSScriptRoot "dist\backup_$(Get-Date -Format yyyyMMdd_HHmmss)"
New-Item -ItemType Directory -Force $backup | Out-Null
# Deadlock Mod Manager moves mods between pakNN slots as they are enabled and
# disabled, so the slot is looked up in its map every time. Writing to a fixed
# pakNN_dir.vpk can overwrite a different mod.
$addons = Join-Path $GameDir 'game\citadel\addons'
$map = Join-Path $addons '.dmm.json'
if (-not (Test-Path $map)) { throw "Missing $map (is Deadlock Mod Manager set up for this game folder?)" }
$entry = (Get-Content $map -Raw | ConvertFrom-Json).mods.$ModManagerId
if (-not $entry) { throw "Mod manager has no mod with id $ModManagerId" }
$deployed = @($entry.currentVpks) + @($entry.disabledVpks) | Where-Object { $_ } | Select-Object -First 1
if (-not $deployed) { throw "Mod manager lists no VPK for $ModManagerId" }
Write-Host "    Mod is $(if ($entry.enabled) { 'ENABLED' } else { 'DISABLED in the mod manager: enable it there to see it in game' })"
$targets = @(
    (Join-Path $addons $deployed),
    (Join-Path $env:LOCALAPPDATA "dev.stormix.deadlock-mod-manager\mods\$ModManagerId\files\bassline_dynamo.vpk")
)
foreach ($t in $targets) {
    if (Test-Path $t) { Copy-Item $t (Join-Path $backup ((Split-Path $t -Leaf) + '.' + [Math]::Abs($t.GetHashCode()))) }
    Copy-Item $vpk $t -Force
    Write-Host "    -> $t"
}
