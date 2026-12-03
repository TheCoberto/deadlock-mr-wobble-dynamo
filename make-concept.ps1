param(
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'concept')
)

$ErrorActionPreference = 'Stop'
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$vertices = [System.Text.StringBuilder]::new()
$faces = [System.Text.StringBuilder]::new()
$script:vertexCount = 0

function Format-Number([double]$Value) {
    $Value.ToString('0.######', $culture)
}

function Add-Vertex([double]$X, [double]$Y, [double]$Z) {
    [void]$vertices.AppendLine("v $(Format-Number $X) $(Format-Number $Y) $(Format-Number $Z)")
    $script:vertexCount++
}

function Start-Object([string]$Name, [string]$Material) {
    [void]$faces.AppendLine("o $Name")
    [void]$faces.AppendLine("usemtl $Material")
    [void]$faces.AppendLine('s 1')
}

function Add-Ellipsoid(
    [string]$Name, [string]$Material,
    [double]$X, [double]$Y, [double]$Z,
    [double]$RadiusX, [double]$RadiusY, [double]$RadiusZ
) {
    $segments = 24
    $rings = 12
    $base = $script:vertexCount
    Start-Object $Name $Material
    Add-Vertex $X $Y ($Z + $RadiusZ)
    for ($i = 1; $i -lt $rings; $i++) {
        $phi = [Math]::PI * $i / $rings
        for ($j = 0; $j -lt $segments; $j++) {
            $theta = 2 * [Math]::PI * $j / $segments
            Add-Vertex ($X + $RadiusX * [Math]::Sin($phi) * [Math]::Cos($theta)) `
                ($Y + $RadiusY * [Math]::Sin($phi) * [Math]::Sin($theta)) `
                ($Z + $RadiusZ * [Math]::Cos($phi))
        }
    }
    Add-Vertex $X $Y ($Z - $RadiusZ)
    $bottom = $script:vertexCount
    for ($j = 0; $j -lt $segments; $j++) {
        $next = ($j + 1) % $segments
        [void]$faces.AppendLine("f $($base + 1) $($base + 2 + $j) $($base + 2 + $next)")
        for ($i = 0; $i -lt $rings - 2; $i++) {
            $a = $base + 2 + $i * $segments + $j
            $b = $base + 2 + $i * $segments + $next
            $c = $b + $segments
            $d = $a + $segments
            [void]$faces.AppendLine("f $a $d $c $b")
        }
        $last = $base + 2 + ($rings - 2) * $segments
        [void]$faces.AppendLine("f $bottom $($last + $next) $($last + $j)")
    }
}

function Add-Disc(
    [string]$Name, [string]$Material,
    [double]$X, [double]$Y, [double]$Z,
    [double]$RadiusX, [double]$RadiusZ, [double]$Depth
) {
    $segments = 32
    $base = $script:vertexCount
    Start-Object $Name $Material
    for ($side = 0; $side -lt 2; $side++) {
        for ($j = 0; $j -lt $segments; $j++) {
            $theta = 2 * [Math]::PI * $j / $segments
            Add-Vertex ($X + $RadiusX * [Math]::Cos($theta)) `
                ($Y + $Depth * $side) ($Z + $RadiusZ * [Math]::Sin($theta))
        }
    }
    $front = @()
    $back = @()
    for ($j = 0; $j -lt $segments; $j++) {
        $next = ($j + 1) % $segments
        $front += $base + 1 + $j
        $back += $base + 1 + $segments + ($segments - 1 - $j)
        [void]$faces.AppendLine("f $($base + 1 + $j) $($base + 1 + $segments + $j) $($base + 1 + $segments + $next) $($base + 1 + $next)")
    }
    [void]$faces.AppendLine("f $($front -join ' ')")
    [void]$faces.AppendLine("f $($back -join ' ')")
}

$materials = @'
newmtl shell
Kd 0.075 0.055 0.12
Ns 45
newmtl jacket
Kd 0.16 0.11 0.23
Ns 25
newmtl rubber
Kd 0.025 0.025 0.045
Ns 12
newmtl metal
Kd 0.27 0.29 0.35
Ns 80
newmtl cyan
Kd 0.03 0.85 0.83
Ke 0.01 0.25 0.24
Ns 80
newmtl orange
Kd 1.0 0.31 0.08
Ke 0.2 0.03 0.0
Ns 60
'@

Add-Ellipsoid 'body' 'jacket' 0 0 1.27 0.72 0.44 0.76
Add-Ellipsoid 'head' 'shell' 0 -0.02 2.15 0.43 0.35 0.40
Add-Ellipsoid 'visor' 'cyan' 0 -0.336 2.17 0.32 0.065 0.115
Add-Ellipsoid 'visor_stripe' 'rubber' 0 -0.398 2.17 0.24 0.025 0.025

foreach ($side in @(-1, 1)) {
    $label = if ($side -lt 0) { 'left' } else { 'right' }
    Add-Ellipsoid "${label}_earcup" 'rubber' ($side * 0.43) -0.01 2.17 0.14 0.30 0.27
    Add-Ellipsoid "${label}_earcup_light" 'orange' ($side * 0.52) -0.17 2.17 0.055 0.055 0.13
    Add-Ellipsoid "${label}_shoulder" 'shell' ($side * 0.67) 0 1.72 0.27 0.32 0.30
    Add-Ellipsoid "${label}_arm" 'jacket' ($side * 0.86) 0 1.74 0.33 0.25 0.24
    Add-Ellipsoid "${label}_cuff" 'metal' ($side * 1.11) -0.02 1.74 0.13 0.26 0.24
    Add-Ellipsoid "${label}_hand" 'rubber' ($side * 1.27) -0.05 1.74 0.19 0.23 0.18
    Add-Ellipsoid "${label}_leg" 'shell' ($side * 0.37) 0.02 0.55 0.28 0.30 0.48
    Add-Ellipsoid "${label}_boot" 'rubber' ($side * 0.37) -0.10 0.19 0.31 0.40 0.19
    Add-Ellipsoid "${label}_boot_light" 'cyan' ($side * 0.37) -0.44 0.20 0.20 0.035 0.045
}

Add-Disc 'speaker_rim' 'metal' 0 -0.465 1.29 0.49 0.49 0.09
Add-Disc 'speaker_cone' 'rubber' 0 -0.49 1.29 0.40 0.40 0.035
Add-Disc 'speaker_ring' 'cyan' 0 -0.505 1.29 0.23 0.23 0.025
Add-Disc 'speaker_center' 'shell' 0 -0.525 1.29 0.16 0.16 0.025
for ($i = -2; $i -le 2; $i++) {
    $height = @(0.08, 0.12, 0.17, 0.12, 0.08)[$i + 2]
    Add-Ellipsoid "equalizer_$($i + 2)" 'orange' ($i * 0.10) -0.43 1.85 0.03 0.035 $height
}

New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$objPath = Join-Path $OutputDirectory 'bassline.obj'
$mtlPath = Join-Path $OutputDirectory 'bassline.mtl'
$encoding = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($mtlPath, $materials + [Environment]::NewLine, $encoding)
[System.IO.File]::WriteAllText($objPath, "mtllib bassline.mtl`n$vertices$faces", $encoding)
Write-Output "Generated $objPath ($script:vertexCount vertices)"
