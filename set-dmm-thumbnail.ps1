<#
.SYNOPSIS
    Sets the picture Deadlock Mod Manager shows for the Bassline mod.

.DESCRIPTION
    The manager keeps a local mod's picture as a data URI in its saved state
    (%APPDATA%\dev.stormix.deadlock-mod-manager\state.json) and rewrites that
    file while it runs, so close the manager first. Backs up state.json and the
    mod's metadata.json to dist\backup_* before changing them.

.EXAMPLE
    .\set-dmm-thumbnail.ps1
#>
param(
    [string]$Image = (Join-Path $PSScriptRoot 'promo\dmm_thumbnail.jpg'),
    [string]$ModManagerId = 'local-c798fd93-d3b5-4c0f-9dc3-a138ea2e102f'
)
$ErrorActionPreference = 'Stop'
if (Get-Process -Name deadlock-mod-manager -ErrorAction SilentlyContinue) { throw 'Close Deadlock Mod Manager first.' }

$state = Join-Path $env:APPDATA 'dev.stormix.deadlock-mod-manager\state.json'
$modDir = Join-Path $env:LOCALAPPDATA "dev.stormix.deadlock-mod-manager\mods\$ModManagerId"
$metadata = Join-Path $modDir 'metadata.json'
foreach ($p in $Image, $state, $metadata) { if (-not (Test-Path $p)) { throw "Missing: $p" } }

$backup = Join-Path $PSScriptRoot "dist\backup_$(Get-Date -Format yyyyMMdd_HHmmss)"
New-Item -ItemType Directory -Force $backup | Out-Null
Copy-Item $state, $metadata $backup

$uri = 'data:image/jpeg;base64,' + [Convert]::ToBase64String([IO.File]::ReadAllBytes($Image))
$text = [IO.File]::ReadAllText($state)
# The state is JSON stored inside a JSON string, so its quotes appear as \".
# Replace the first image of this mod's entry (an SVG or an earlier picture).
$id = [regex]::Escape($ModManagerId)
$pattern = '(\\"id\\":\\"' + $id + '\\".{0,800}?\\"images\\":\[\\")data:image/[^\\]*'
$count = ([regex]::Matches($text, $pattern)).Count
if ($count -eq 0) { throw "No image entry found for $ModManagerId in state.json" }
$text = [regex]::Replace($text, $pattern, { param($m) $m.Groups[1].Value + $uri })
[IO.File]::WriteAllText($state, $text, [Text.UTF8Encoding]::new($false))

Copy-Item $Image (Join-Path $modDir 'preview.jpg') -Force
$meta = [IO.File]::ReadAllText($metadata) -replace '"preview":\s*"[^"]*"', '"preview": "preview.jpg"'
[IO.File]::WriteAllText($metadata, $meta, [Text.UTF8Encoding]::new($false))
Write-Host "Set the picture in $count place(s). Backup: $backup"
