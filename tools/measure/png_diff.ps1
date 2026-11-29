# png_diff.ps1 — число различающихся пикселей между двумя PNG в области.
#
# Зачем: сравнивать раскладку между патчами по числам. Мир анимируется,
# поэтому сравнивать надо область HUD (нижняя панель), а не весь кадр.
#
# Параметры: -PathA <png> -PathB <png> [-Rect "x,y,w,h"] [-Tol 8]
param(
    [Parameter(Mandatory = $true)][string]$PathA,
    [Parameter(Mandatory = $true)][string]$PathB,
    [string]$Rect,
    [int]$Tol = 8
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$imgA = [System.Drawing.Bitmap]::FromFile($PathA)
$imgB = [System.Drawing.Bitmap]::FromFile($PathB)
if ($imgA.Width -ne $imgB.Width -or $imgA.Height -ne $imgB.Height) {
    Write-Output ("size mismatch: {0}x{1} vs {2}x{3}" -f $imgA.Width, $imgA.Height, $imgB.Width, $imgB.Height)
    exit 1
}
if ($Rect) { $p = $Rect.Split(","); $x0 = [int]$p[0]; $y0 = [int]$p[1]; $rw = [int]$p[2]; $rh = [int]$p[3] }
else { $x0 = 0; $y0 = 0; $rw = $imgA.Width; $rh = $imgA.Height }
$diff = 0; $tot = 0; $strong = 0; $sum = 0.0
$minX = $x0 + $rw; $maxX = $x0; $minY = $y0 + $rh; $maxY = $y0
for ($y = $y0; $y -lt $y0 + $rh; $y += 2) {
    for ($x = $x0; $x -lt $x0 + $rw; $x += 2) {
        $ca = $imgA.GetPixel($x, $y); $cb = $imgB.GetPixel($x, $y)
        $tot++
        $d = ([Math]::Abs($ca.R - $cb.R) + [Math]::Abs($ca.G - $cb.G) + [Math]::Abs($ca.B - $cb.B)) / 3.0
        $sum += $d
        if ($d -gt 40) { $strong++ }
        if ($d -gt $Tol) {
            $diff++
            if ($x -lt $minX) { $minX = $x }
            if ($x -gt $maxX) { $maxX = $x }
            if ($y -lt $minY) { $minY = $y }
            if ($y -gt $maxY) { $maxY = $y }
        }
    }
}
$imgA.Dispose(); $imgB.Dispose()
if ($diff -eq 0) {
    Write-Output ("{0} vs {1}: identical in region (0 of {2})" -f (Split-Path $PathA -Leaf), (Split-Path $PathB -Leaf), $tot)
} else {
    Write-Output ("{0} vs {1}: {2}/{3} differ ({4:P2}), strong(>40) {5:P2}, mean|d| {6:N2}, bbox {7},{8} {9}x{10}" -f `
        (Split-Path $PathA -Leaf), (Split-Path $PathB -Leaf), $diff, $tot, ($diff / [double]$tot), `
        ($strong / [double]$tot), ($sum / [double]$tot), $minX, $minY, ($maxX - $minX), ($maxY - $minY))
}