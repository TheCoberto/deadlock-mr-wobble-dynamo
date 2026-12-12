<#
.SYNOPSIS
    Makes Mr. Wobble's UI art: hero portraits, hero-page background and name.

    Run make_portraits.py (Blender) first; it renders the raw portraits. This
    scales them to the sizes of Dynamo's own UI images (his internal name is
    "sumo"), adds the cracked (critical) and sparkly (gloat) touches, paints
    the background and writes the "MR. WOBBLE" name as an SVG. Everything goes
    under addon\panorama\images\heroes, named after the Dynamo file it
    replaces; build.ps1 compiles them and gives them the game's file names.
#>
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$raw = Join-Path $PSScriptRoot '..\tools\bassline-dynamo\portraits_raw'
$heroes = Join-Path $PSScriptRoot 'addon\panorama\images\heroes'
New-Item -ItemType Directory -Force (Join-Path $heroes 'backgrounds'), (Join-Path $heroes 'hero_names') | Out-Null

function Scale-Image($name, $w, $h) {
    $source = [Drawing.Image]::FromFile((Join-Path $raw "$name.png"))
    $bitmap = New-Object Drawing.Bitmap $w, $h, ([Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [Drawing.Graphics]::FromImage($bitmap)
    $g.InterpolationMode = 'HighQualityBicubic'; $g.SmoothingMode = 'AntiAlias'; $g.PixelOffsetMode = 'HighQuality'
    $g.DrawImage($source, 0, 0, $w, $h)
    $source.Dispose()
    return @($bitmap, $g)
}

function Save-Png($bitmap, $g, $path) {
    $g.Dispose()
    $bitmap.Save($path, [Drawing.Imaging.ImageFormat]::Png)
    $bitmap.Dispose()
}

function Pt($x, $y) { New-Object Drawing.PointF ([single]$x), ([single]$y) }

# Plain card, small icon and vertical portrait.
foreach ($shot in @(@('card', 280, 380, 'sumo_card.png'), @('sm', 128, 128, 'sumo_sm.png'), @('vertical', 120, 200, 'sumo_vertical.png'))) {
    $b, $g = Scale-Image $shot[0] $shot[1] $shot[2]
    Save-Png $b $g (Join-Path $heroes $shot[3])
}

# Critical: grime and a cracked mask, like Dynamo's cracked dome.
$b, $g = Scale-Image 'card_critical' 280 380
$grime = New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb(32, 40, 20, 30))
$random = New-Object Random 7
for ($i = 0; $i -lt 14; $i++) {
    $x = $random.Next(10, 270); $y = $random.Next(150, 375); $r = $random.Next(3, 8)
    if ($b.GetPixel([Math]::Min($x, 279), [Math]::Min($y, 379)).A -gt 200) { $g.FillEllipse($grime, $x - $r, $y - $r * 0.7, $r * 2, $r * 1.4) }
}
$crack = New-Object Drawing.Pen ([Drawing.Color]::FromArgb(235, 255, 255, 255)), 2.2
$crack.LineJoin = 'Round'
$g.DrawLines($crack, [Drawing.PointF[]]@((Pt 182 64), (Pt 168 82), (Pt 176 92), (Pt 158 112), (Pt 163 124), (Pt 148 140)))
$crack.Width = 1.4
$g.DrawLines($crack, [Drawing.PointF[]]@((Pt 176 92), (Pt 194 104), (Pt 200 122)))
$g.DrawLines($crack, [Drawing.PointF[]]@((Pt 168 82), (Pt 152 80), (Pt 140 70)))
Save-Png $b $g (Join-Path $heroes 'sumo_card_critical.png')

# Gloat: neon sparkles round his head.
$b, $g = Scale-Image 'card_gloat' 280 380
$g.SmoothingMode = 'AntiAlias'
function Sparkle($g, $x, $y, $size, $colour) {
    $path = New-Object Drawing.Drawing2D.GraphicsPath
    $t = $size * 0.18
    $path.AddPolygon([Drawing.PointF[]]@((Pt $x ($y - $size)), (Pt ($x + $t) ($y - $t)), (Pt ($x + $size) $y), (Pt ($x + $t) ($y + $t)),
        (Pt $x ($y + $size)), (Pt ($x - $t) ($y + $t)), (Pt ($x - $size) $y), (Pt ($x - $t) ($y - $t))))
    $halo = New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb(60, $colour))
    $g.FillEllipse($halo, $x - $size * 0.7, $y - $size * 0.7, $size * 1.4, $size * 1.4)
    $g.FillPath((New-Object Drawing.SolidBrush $colour), $path)
}
$pink = [Drawing.Color]::FromArgb(255, 255, 120, 200); $mint = [Drawing.Color]::FromArgb(255, 140, 255, 220); $white = [Drawing.Color]::White
Sparkle $g 48 58 16 $pink; Sparkle $g 236 40 12 $mint; Sparkle $g 250 120 8 $white
Sparkle $g 30 140 9 $mint; Sparkle $g 210 14 7 $white; Sparkle $g 86 22 6 $white
Save-Png $b $g (Join-Path $heroes 'sumo_card_gloat.png')

# Hero-page background: a neon disc on the right like Dynamo's collage disc,
# with halftone dots, slashes and his glyph; transparent on the left.
$W, $H = 4096, 2312
$bg = New-Object Drawing.Bitmap $W, $H, ([Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [Drawing.Graphics]::FromImage($bg)
$g.SmoothingMode = 'AntiAlias'
$disc = New-Object Drawing.Drawing2D.GraphicsPath
$disc.AddEllipse(1750, 80, 2500, 2500)
$g.SetClip($disc)
$fill = New-Object Drawing.Drawing2D.LinearGradientBrush (New-Object Drawing.Rectangle 1750, 80, 2500, 2500),
    ([Drawing.Color]::FromArgb(255, 60, 12, 85)), ([Drawing.Color]::FromArgb(255, 150, 24, 110)), 55.0
$g.FillRectangle($fill, 1750, 80, 2500, 2500)
$dots = New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb(70, 255, 90, 180))
for ($y = 100; $y -lt $H; $y += 34) {
    for ($x = 1760; $x -lt $W; $x += 34) {
        $r = 13 * [Math]::Max(0, [Math]::Min(1, ($x - 1900) / 1800.0 - ($y - 1300) / 2600.0))
        if ($r -gt 1) { $g.FillEllipse($dots, $x - $r, $y - $r, 2 * $r, 2 * $r) }
    }
}
$slash = New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb(150, 40, 230, 190))
$g.FillPolygon($slash, [Drawing.PointF[]]@((Pt 1900 2312), (Pt 2700 300), (Pt 2800 300), (Pt 2000 2312)))
$g.FillPolygon((New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb(110, 20, 8, 30))),
    [Drawing.PointF[]]@((Pt 3000 2312), (Pt 4096 700), (Pt 4096 2312)))
# His glyph: a Y in an octagon, neon pink with a soft glow.
$octagon = [Drawing.PointF[]]@((Pt 2780 520), (Pt 3480 520), (Pt 3700 760), (Pt 3640 1350), (Pt 3480 1560), (Pt 2780 1560), (Pt 2600 1350), (Pt 2560 760))
foreach ($pass in @(@(90, 40), @(60, 70), @(26, 255))) {
    $pen = New-Object Drawing.Pen ([Drawing.Color]::FromArgb($pass[1], 255, 60, 170)), $pass[0]
    $pen.LineJoin = 'Round'; $pen.StartCap = 'Round'; $pen.EndCap = 'Round'
    $g.DrawPolygon($pen, $octagon)
    $g.DrawLine($pen, 2850, 720, 3130, 1060); $g.DrawLine($pen, 3410, 720, 3130, 1060); $g.DrawLine($pen, 3130, 1060, 3130, 1420)
}
$g.ResetClip()
$edge = New-Object Drawing.Pen ([Drawing.Color]::FromArgb(200, 255, 90, 190)), 6
$g.DrawLine($edge, 2600, 40, 4096, 200); $g.DrawLine($edge, 1000, 1700, 1900, 2150)
Save-Png $bg $g (Join-Path $heroes 'backgrounds\dynamo_bg.png')

# Name: "MR. WOBBLE" in white, as filled paths, the size of Dynamo's name art.
$path = New-Object Drawing.Drawing2D.GraphicsPath
$font = New-Object Drawing.FontFamily 'Impact'
$path.AddString('MR. WOBBLE', $font, 0, 400, (Pt 0 0), [Drawing.StringFormat]::GenericTypographic)
$box = $path.GetBounds()
$scale = [Math]::Min(1640 / $box.Width, 440 / $box.Height)
$m = New-Object Drawing.Drawing2D.Matrix
$m.Translate((1718 - $box.Width * $scale) / 2, (525 - $box.Height * $scale) / 2)
$m.Scale($scale, $scale)
$m.Translate(-$box.X, -$box.Y)
$path.Transform($m)
$points = $path.PathPoints; $types = $path.PathTypes
$d = New-Object Text.StringBuilder
$inv = [Globalization.CultureInfo]::InvariantCulture
for ($i = 0; $i -lt $points.Length; $i++) {
    $kind = $types[$i] -band 7
    $p = $points[$i].X.ToString('0.##', $inv) + ' ' + $points[$i].Y.ToString('0.##', $inv)
    if ($kind -eq 0) { [void]$d.Append("M$p ") }
    elseif ($kind -eq 1) { [void]$d.Append("L$p ") }
    else { [void]$d.Append("C$p "); $i++; [void]$d.Append(($points[$i].X.ToString('0.##', $inv) + ' ' + $points[$i].Y.ToString('0.##', $inv)) + ' '); $i++
           [void]$d.Append(($points[$i].X.ToString('0.##', $inv) + ' ' + $points[$i].Y.ToString('0.##', $inv)) + ' ') }
    if ($types[$i] -band 0x80) { [void]$d.Append('Z ') }
}
$svg = "<svg width=`"1718`" height=`"525`" viewBox=`"0 0 1718 525`" fill=`"none`" xmlns=`"http://www.w3.org/2000/svg`">`n<path fill-rule=`"evenodd`" d=`"$($d.ToString().Trim())`" fill=`"white`"/>`n</svg>`n"
foreach ($n in 'dynamo.svg', 'dynamo_localized.svg') {
    [IO.File]::WriteAllText((Join-Path $heroes "hero_names\$n"), $svg)
}
Write-Host "UI art written to $heroes"
