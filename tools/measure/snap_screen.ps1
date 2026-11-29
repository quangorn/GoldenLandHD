# snap_screen.ps1 — снимок окна игры (DPI-aware, GDI).
#
# Почему так:
#  * Процесс PowerShell по умолчанию не DPI-aware, и CopyFromScreen отдаёт
#    масштабированные координаты: на 4K с масштабом 175% это 2194x1234 вместо
#    3840x2160 — в кадр попадает только часть экрана.
#  * SetProcessDpiAwareness(2) (per-monitor) до первого вызова GDI даёт
#    физические пиксели и точный GetWindowRect.
#  * PrintWindow/BitBlt по HWND дают чёрный кадр (DirectDraw), а захват
#    экрана в borderless-режиме берёт реальную картинку из композиции DWM.
#
# Параметры:
#   -OutFile <png>          обязательный
#   -Class GX-Class         класс окна движка
#   -Rect x,y,w,h           вместо окна — явная область (физические пиксели)
#   -WholeScreen            весь виртуальный экран
#   -Grayscale              сохранить в градациях серого
param(
    [Parameter(Mandatory = $true)][string]$OutFile,
    [string]$Class = 'GX-Class',
    [int[]]$Rect,
    [switch]$WholeScreen,
    [switch]$Grayscale
)
$ErrorActionPreference = 'Stop'

Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class GLS {
    [DllImport("shcore.dll")] public static extern int SetProcessDpiAwareness(int a);
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int GetClassName(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT r);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern int GetSystemMetrics(int i);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    public static IntPtr FindByClass(string cls) {
        IntPtr found = IntPtr.Zero;
        EnumWindows(delegate(IntPtr h, IntPtr l) {
            var sb = new StringBuilder(256);
            GetClassName(h, sb, 256);
            if (sb.ToString() == cls && IsWindowVisible(h)) { found = h; return false; }
            return true;
        }, IntPtr.Zero);
        return found;
    }
}
"@
[void][GLS]::SetProcessDpiAwareness(2)   # PROCESS_PER_MONITOR_DPI_AWARE

Add-Type -AssemblyName System.Drawing

$x = 0; $y = 0; $w = 0; $h = 0
if ($Rect -and $Rect.Count -eq 4) {
    $x = $Rect[0]; $y = $Rect[1]; $w = $Rect[2]; $h = $Rect[3]
} elseif ($WholeScreen) {
    $x = 0; $y = 0
    $w = [GLS]::GetSystemMetrics(78)   # SM_CXVIRTUALSCREEN
    $h = [GLS]::GetSystemMetrics(79)   # SM_CYVIRTUALSCREEN
} else {
    $hwnd = [GLS]::FindByClass($Class)
    if ($hwnd -eq [IntPtr]::Zero) { Write-Output ("window class '{0}' not found" -f $Class); exit 1 }
    $r = New-Object GLS+RECT
    [void][GLS]::GetWindowRect($hwnd, [ref]$r)
    $x = $r.L; $y = $r.T; $w = $r.R - $r.L; $h = $r.B - $r.T
    Write-Output ("window {0}x{1} at ({2},{3})" -f $w, $h, $x, $y)
}

$bmp = New-Object System.Drawing.Bitmap $w, $h
$gfx = [System.Drawing.Graphics]::FromImage($bmp)
$gfx.CopyFromScreen($x, $y, 0, 0, (New-Object System.Drawing.Size $w, $h))
$gfx.Dispose()

if ($Grayscale) {
    $gray = New-Object System.Drawing.Bitmap $w, $h
    $gg = [System.Drawing.Graphics]::FromImage($gray)
    $cm = New-Object System.Drawing.Imaging.ColorMatrix
    $cm.Matrix00 = 0.299; $cm.Matrix01 = 0.299; $cm.Matrix02 = 0.299
    $cm.Matrix10 = 0.587; $cm.Matrix11 = 0.587; $cm.Matrix12 = 0.587
    $cm.Matrix20 = 0.114; $cm.Matrix21 = 0.114; $cm.Matrix22 = 0.114
    $cm.Matrix33 = 1
    $attrs = New-Object System.Drawing.Imaging.ImageAttributes
    $attrs.SetColorMatrix($cm)
    $gg.DrawImage($bmp, (New-Object System.Drawing.Rectangle 0, 0, $w, $h),
                  0, 0, $w, $h, [System.Drawing.GraphicsUnit]::Pixel, $attrs)
    $gg.Dispose(); $bmp.Dispose(); $bmp = $gray
}

# Доля не-чёрных пикселей — быстрый признак, что кадр не пустой.
$nonBlack = 0; $total = 0
$sx = [Math]::Max(1, [int]($w / 64)); $sy = [Math]::Max(1, [int]($h / 64))
for ($yy = 0; $yy -lt $h; $yy += $sy) {
    for ($xx = 0; $xx -lt $w; $xx += $sx) {
        $c = $bmp.GetPixel($xx, $yy); $total++
        if ($c.R + $c.G + $c.B -gt 12) { $nonBlack++ }
    }
}

$dir = Split-Path -Parent $OutFile
if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
$bmp.Save($OutFile, [System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()
Write-Output ("saved {0} ({1}x{2}), non-black {3:P0}" -f $OutFile, $w, $h, ($nonBlack / [Math]::Max(1, $total)))
