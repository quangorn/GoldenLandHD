# flask_bbox.ps1 — положение красной колбы (элемент HUD-ряда) на снимке.
#
# Зачем: сравнивать раскладку ряда между патчами по числам, а не на глаз.
# Красная колба — самый заметный элемент ряда: R высокий, G и B низкие.
#
# Параметры: -Image <png> [-XMax 800] [-YMin 1500]
param(
    [Parameter(Mandatory = $true)][string]$Image,
    [int]$XMax = 800,
    [int]$YMin = 1500
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$bmp = [System.Drawing.Bitmap]::FromFile($Image)
$w = $bmp.Width; $h = $bmp.Height
$minX = $w; $maxX = 0; $minY = $h; $maxY = 0; $n = 0
for ($y = $YMin; $y -lt $h; $y += 2) {
    for ($x = 0; $x -lt [Math]::Min($XMax, $w); $x += 2) {
        $c = $bmp.GetPixel($x, $y)
        if ($c.R -gt 110 -and $c.G -lt 70 -and $c.B -lt 70) {
            $n++
            if ($x -lt $minX) { $minX = $x }
            if ($x -gt $maxX) { $maxX = $x }
            if ($y -lt $minY) { $minY = $y }
            if ($y -gt $maxY) { $maxY = $y }
        }
    }
}
$bmp.Dispose()
if ($n -lt 30) {
    Write-Output ("{0}: red flask not found (n={1})" -f (Split-Path $Image -Leaf), $n)
    exit 1
}
Write-Output ("{0}: bbox {1},{2} {3}x{4}  (w/h={5:N2})" -f `
    (Split-Path $Image -Leaf), $minX, $minY, ($maxX - $minX), ($maxY - $minY), `
    (($maxX - $minX) / [double]($maxY - $minY)))