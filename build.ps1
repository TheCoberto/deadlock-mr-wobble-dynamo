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
# Belly jiggle: simulate Dynamo's belly bones as a cloth chain, the same way his
# bag swings. Each joint springs back towards the animated pose (goal strength)
# and is softer further out along the chain, so the belly wobbles and settles.
$bellyJoints = @(
    @('belly_1', '', 0.60, 0.12), @('belly_2', 'belly_1', 0.45, 0.10), @('belly_3', 'belly_2', 0.35, 0.08),
    @('belly_4', 'belly_3', 0.30, 0.06), @('belly_5', 'belly_4', 0.25, 0.05), @('belly_end', 'belly_5', 0.20, 0.04))
$jointText = foreach ($j in $bellyJoints) {
    $parent = if ($j[1]) { "joint_parent = `"$($j[1])`"" } else { '' }
@"
{
joint_name = "$($j[0])"
$parent
simulate = true
lock_translation = true
goal_strength = $($j[2])
goal_damping = $($j[3])
gravity_z = 0.0
twist_relax = 0.0
world_collision = false
world_friction = 0.0
ground_friction = 0.0
collision_radius = 0.0
stray_radius = 0.0
stray_radius_stretchiness = 0.0
friction = 0.0
extrude_sides = 4
extrude_radius = 5.0
extrude_twist = 0.0
bend_spring = 0.0
torsion_spring = 0.0
extra_iterations = 3
suspender = 0.0
},
"@
}
$bellyChain = "{`r`n_class = `"ClothChain`"`r`nname = `"belly`"`r`nroot_bone = `"belly_1`"`r`nchain =`r`n{`r`njoints =`r`n[`r`n$($jointText -join "`r`n")`r`n]`r`n}`r`n},`r`n"
$chainAnchor = '(?m)^(\t*)\{(\s*_class = "ClothChain"\s*name = "bag_main")'
if ($source -notmatch $chainAnchor) { throw 'Reference ModelDoc has no bag cloth chain to place the belly chain beside' }
$source = [regex]::new($chainAnchor).Replace($source, { param($m) $bellyChain + $m.Groups[1].Value + '{' + $m.Groups[2].Value }, 1)
$vmdl = Join-Path $vmdlDir 'dynamo.vmdl'
[IO.File]::WriteAllText($vmdl, $source, [Text.UTF8Encoding]::new($true))

Write-Host '3/5 Compiling'
& (Join-Path $csdk 'game\bin\win64\resourcecompiler.exe') -nop4 -fshallow2 -game (Join-Path $csdk 'game\citadel') $vmdl |
    Where-Object { $_ -match 'ERROR|failed|compiled,' } | ForEach-Object { Write-Host "    $_" }
if ($LASTEXITCODE -ne 0) { throw "Resource compiler failed ($LASTEXITCODE)" }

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
