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

function Add-Heart(
    [string]$Name, [string]$Material,
    [double]$X, [double]$Y, [double]$Z,
    [double]$RadiusX, [double]$RadiusZ, [double]$Depth
) {
    $segments = 32
    $base = $script:vertexCount
    Start-Object $Name $Material
    Add-Vertex $X ($Y - $Depth / 2) $Z
    for ($i = 0; $i -lt $segments; $i++) {
        $angle = 2 * [Math]::PI * $i / $segments
        $sin = [Math]::Sin($angle)
        # Flatten the parametric heart curve onto the hat's front.
        $heartX = 16 * $sin * $sin * $sin
        $heartZ = 13 * [Math]::Cos($angle) - 5 * [Math]::Cos(2 * $angle) -
            2 * [Math]::Cos(3 * $angle) - [Math]::Cos(4 * $angle)
        Add-Vertex ($X + $RadiusX * $heartX / 16) ($Y - $Depth / 2) `
            ($Z + $RadiusZ * ($heartZ + 5) / 11)
    }
    $backCenter = $script:vertexCount + 1
    Add-Vertex $X ($Y + $Depth / 2) $Z
    for ($i = 0; $i -lt $segments; $i++) {
        $angle = 2 * [Math]::PI * $i / $segments
        $sin = [Math]::Sin($angle)
        $heartX = 16 * $sin * $sin * $sin
        $heartZ = 13 * [Math]::Cos($angle) - 5 * [Math]::Cos(2 * $angle) -
            2 * [Math]::Cos(3 * $angle) - [Math]::Cos(4 * $angle)
        Add-Vertex ($X + $RadiusX * $heartX / 16) ($Y + $Depth / 2) `
            ($Z + $RadiusZ * ($heartZ + 5) / 11)
    }

    $frontCenter = $base + 1
    for ($i = 0; $i -lt $segments; $i++) {
        $next = ($i + 1) % $segments
        $front = $base + 2 + $i
        $frontNext = $base + 2 + $next
        $back = $backCenter + 1 + $i
        $backNext = $backCenter + 1 + $next
        [void]$faces.AppendLine("f $frontCenter $frontNext $front")
        [void]$faces.AppendLine("f $backCenter $back $backNext")
        [void]$faces.AppendLine("f $front $back $backNext $frontNext")
    }
}

function Add-Box(
    [string]$Name, [string]$Material,
    [double]$X0, [double]$Y0, [double]$Z0,
    [double]$X1, [double]$Y1, [double]$Z1
) {
    $b = $script:vertexCount
    Start-Object $Name $Material
    foreach ($x in $X0, $X1) { foreach ($y in $Y0, $Y1) { foreach ($z in $Z0, $Z1) { Add-Vertex $x $y $z } } }
    # Vertex order: index = 4*xi + 2*yi + zi (+1 for OBJ)
    foreach ($f in @('1 2 4 3', '5 7 8 6', '1 5 6 2', '3 4 8 7', '1 3 7 5', '2 6 8 4')) {
        [void]$faces.AppendLine('f ' + (($f -split ' ' | ForEach-Object { $b + [int]$_ }) -join ' '))
    }
}

function Add-VCylinder(
    [string]$Name, [string]$Material,
    [double]$X, [double]$Y, [double]$Z0, [double]$Z1,
    [double]$RadiusX, [double]$RadiusY
) {
    $segments = 32
    $base = $script:vertexCount
    Start-Object $Name $Material
    foreach ($z in $Z0, $Z1) {
        for ($j = 0; $j -lt $segments; $j++) {
            $theta = 2 * [Math]::PI * $j / $segments
            Add-Vertex ($X + $RadiusX * [Math]::Cos($theta)) ($Y + $RadiusY * [Math]::Sin($theta)) $z
        }
    }
    $bottom = @()
    for ($j = 0; $j -lt $segments; $j++) {
        $next = ($j + 1) % $segments
        $bottom += $base + 1 + ($segments - 1 - $j)
        [void]$faces.AppendLine("f $($base + 1 + $j) $($base + 1 + $next) $($base + 1 + $segments + $next) $($base + 1 + $segments + $j)")
    }
    [void]$faces.AppendLine("f $($bottom -join ' ')")
}

$materials = @'
newmtl suit
Kd 1.0 0.36 0.03
Ns 35
newmtl white
Kd 0.92 0.92 0.94
Ns 30
newmtl hat
Kd 0.2 0.05 0.3
Ns 55
newmtl heart
Kd 0.85 0.05 0.45
Ke 0.6 0.02 0.3
Ns 60
newmtl mint
Kd 0.45 0.88 0.75
Ns 30
'@

# Coordinates: Z up, -Y is the front. Built in Dynamo's rest pose (arms out)
# so the animations drive it cleanly; the rig script fits it to Dynamo's height.

# Torso: one big round belly with a slightly narrower chest on top.
Add-Ellipsoid 'belly' 'suit' 0 -0.04 1.16 0.78 0.62 0.80
Add-Ellipsoid 'belly_front' 'suit' 0 -0.16 1.02 0.66 0.56 0.62
Add-Ellipsoid 'chest' 'suit' 0 0.02 1.72 0.68 0.56 0.42
Add-Ellipsoid 'hips' 'suit' 0 0.02 0.62 0.62 0.52 0.34

# Mask: a black, rounded, full-head cowl with the magenta neon glyph on the front.
Add-VCylinder 'mask_side' 'hat' 0 -0.14 1.95 2.56 0.32 0.31
Add-Ellipsoid 'mask_top' 'hat' 0 -0.14 2.56 0.32 0.31 0.08
$front = -0.462
Add-Box 'glyph_bar' 'heart' -0.19 ($front - 0.02) 2.36 0.19 ($front + 0.03) 2.42
Add-Box 'glyph_stem' 'heart' -0.035 ($front - 0.02) 2.04 0.035 ($front + 0.03) 2.36
foreach ($side in @(-1, 1)) {
    Add-Box "glyph_hook_$side" 'heart' ($side * 0.13 - 0.035) ($front - 0.02) 2.27 ($side * 0.13 + 0.035) ($front + 0.03) 2.36
}

foreach ($side in @(-1, 1)) {
    $label = if ($side -lt 0) { 'left' } else { 'right' }
    Add-Ellipsoid "${label}_shoulder" 'suit' ($side * 0.56) 0.01 1.94 0.26 0.26 0.24
    Add-Ellipsoid "${label}_upper_arm" 'suit' ($side * 0.68) 0 2.01 0.22 0.21 0.20
    Add-Ellipsoid "${label}_forearm" 'suit' ($side * 0.84) 0 2.04 0.18 0.18 0.17
    Add-Ellipsoid "${label}_stripe" 'white' ($side * 0.70) 0 2.20 0.30 0.06 0.03
    Add-Ellipsoid "${label}_glove" 'white' ($side * 0.99) -0.02 2.04 0.13 0.14 0.16
    Add-Ellipsoid "${label}_glove_tip" 'mint' ($side * 1.08) -0.02 2.04 0.07 0.12 0.13
    Add-Ellipsoid "${label}_leg" 'suit' ($side * 0.32) 0.02 0.42 0.24 0.26 0.36
    Add-Ellipsoid "${label}_leg_stripe" 'white' ($side * 0.55) 0.02 0.48 0.03 0.05 0.34
    Add-Ellipsoid "${label}_boot" 'white' ($side * 0.33) -0.06 0.13 0.20 0.26 0.13
    Add-Ellipsoid "${label}_boot_toe" 'mint' ($side * 0.33) -0.23 0.10 0.14 0.10 0.09
}

New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$objPath = Join-Path $OutputDirectory 'bassline.obj'
$mtlPath = Join-Path $OutputDirectory 'bassline.mtl'
$encoding = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($mtlPath, $materials + [Environment]::NewLine, $encoding)
[System.IO.File]::WriteAllText($objPath, "mtllib bassline.mtl`n$vertices$faces", $encoding)
Write-Output "Generated $objPath ($script:vertexCount vertices)"
