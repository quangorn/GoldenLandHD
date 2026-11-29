# window_info.ps1 — метрики окна игры и экрана (DPI-aware).
#
# Зачем: при borderless-режиме окно DDrawCompat должно совпадать с кадром
# (3840x2160). Если окно меньше рабочей области, низ кадра (нижняя панель)
# не попадает на экран — снимок обрезан снизу.
#
# Параметры: -Class GX-Class
param([string]$Class = 'GX-Class')
$ErrorActionPreference = 'Stop'
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class GLW {
    [DllImport("shcore.dll")] public static extern int SetProcessDpiAwareness(int a);
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int GetClassName(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT r);
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hWnd, out RECT r);
    [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr hWnd, ref POINT p);
    [DllImport("user32.dll")] public static extern int GetSystemMetrics(int i);
    [DllImport("user32.dll")] public static extern bool SystemParametersInfo(int a, int b, out RECT r, int c);
    [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr h, int i);
    [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr h);
    [DllImport("gdi32.dll")] public static extern int GetDeviceCaps(IntPtr hdc, int index);
    [DllImport("user32.dll")] public static extern IntPtr GetDC(IntPtr h);
    [DllImport("user32.dll")] public static extern int ReleaseDC(IntPtr h, IntPtr dc);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
    public static IntPtr FindByClass(string cls) {
        IntPtr found = IntPtr.Zero;
        EnumWindows(delegate(IntPtr h, IntPtr l) {
            var sb = new StringBuilder(256);
            GetClassName(h, sb, 256);
            if (sb.ToString() == cls) { found = h; return false; }
            return true;
        }, IntPtr.Zero);
        return found;
    }
}
"@
[void][GLW]::SetProcessDpiAwareness(2)

$hwnd = [GLW]::FindByClass($Class)
if ($hwnd -eq [IntPtr]::Zero) { Write-Output ("window class '{0}' not found" -f $Class); exit 1 }

$wr = New-Object GLW+RECT; [void][GLW]::GetWindowRect($hwnd, [ref]$wr)
$cr = New-Object GLW+RECT; [void][GLW]::GetClientRect($hwnd, [ref]$cr)
$p  = New-Object GLW+POINT; [void][GLW]::ClientToScreen($hwnd, [ref]$p)
$wa = New-Object GLW+RECT; [void][GLW]::SystemParametersInfo(0x0030, 0, [ref]$wa, 0)

$hdc = [GLW]::GetDC([IntPtr]::Zero)
$bits = [GLW]::GetDeviceCaps($hdc, 12)     # BITSPIXEL
$hz   = [GLW]::GetDeviceCaps($hdc, 116)    # VREFRESH
[void][GLW]::ReleaseDC([IntPtr]::Zero, $hdc)

$style = [GLW]::GetWindowLong($hwnd, -16)
$exstyle = [GLW]::GetWindowLong($hwnd, -20)

Write-Output ("screen      {0}x{1}" -f [GLW]::GetSystemMetrics(0), [GLW]::GetSystemMetrics(1))
Write-Output ("virtual     {0}x{1}" -f [GLW]::GetSystemMetrics(78), [GLW]::GetSystemMetrics(79))
Write-Output ("workarea    {0},{1} {2}x{3}" -f $wa.L, $wa.T, ($wa.R - $wa.L), ($wa.B - $wa.T))
Write-Output ("window rect {0},{1} {2}x{3}" -f $wr.L, $wr.T, ($wr.R - $wr.L), ($wr.B - $wr.T))
Write-Output ("client rect {0}x{1} at screen {2},{3}" -f ($cr.R - $cr.L), ($cr.B - $cr.T), $p.X, $p.Y)
Write-Output ("display     {0} bpp, {1} Hz, maximized={2}" -f $bits, $hz, [GLW]::IsZoomed($hwnd))
Write-Output ("style       0x{0:x8}  exstyle 0x{1:x8}" -f $style, $exstyle)
Write-Output ("popup={0} caption={1} thickframe={2} topmost={3}" -f `
    (($style -band 0x80000000) -ne 0), (($style -band 0x00C00000) -ne 0), `
    (($style -band 0x00040000) -ne 0), (($exstyle -band 0x00000008) -ne 0))
