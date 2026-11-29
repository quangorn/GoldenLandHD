# force_window.ps1 — форсировать окну игры полный размер экрана.
#
# Зачем: DDrawCompat в borderless делает окно по рабочей области (на этом
# стенде 3840x2050 при кадре 3840x2160), поэтому низ кадра — нижняя панель —
# не попадает на экран. Скрипт держит окно в 3840x2160; кадр ложится 1:1.
#
# Параметры:
#   -Class GX-Class   класс окна движка
#   -Seconds 6        сколько секунд держать размер
#   -Every 150        период проверки, мс
#   -Width/-Height    целевой размер (по умолчанию — полный экран)
param(
    [string]$Class = 'GX-Class',
    [int]$Seconds = 6,
    [int]$Every = 150,
    [int]$Width = 0,
    [int]$Height = 0
)
$ErrorActionPreference = 'Stop'
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class GLF {
    [DllImport("shcore.dll")] public static extern int SetProcessDpiAwareness(int a);
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int GetClassName(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT r);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] public static extern int GetSystemMetrics(int i);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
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
[void][GLF]::SetProcessDpiAwareness(2)

if ($Width -le 0)  { $Width  = [GLF]::GetSystemMetrics(0) }
if ($Height -le 0) { $Height = [GLF]::GetSystemMetrics(1) }

$hwnd = [GLF]::FindByClass($Class)
if ($hwnd -eq [IntPtr]::Zero) { Write-Output ("window class '{0}' not found" -f $Class); exit 1 }

$deadline = (Get-Date).AddSeconds($Seconds)
$changed = 0
# SWP_NOSENDCHANGING(0x0400)|SWP_NOZORDER(0x0004)|SWP_NOACTIVATE(0x0010)|SWP_SHOWWINDOW(0x0040)
$flags = 0x0454
while ((Get-Date) -lt $deadline) {
    $r = New-Object GLF+RECT
    [void][GLF]::GetWindowRect($hwnd, [ref]$r)
    $w = $r.R - $r.L; $h = $r.B - $r.T
    if ($w -ne $Width -or $h -ne $Height -or $r.L -ne 0 -or $r.T -ne 0) {
        [void][GLF]::SetWindowPos($hwnd, [IntPtr]::Zero, 0, 0, $Width, $Height, $flags)
        $changed++
    }
    Start-Sleep -Milliseconds $Every
}
$r = New-Object GLF+RECT
[void][GLF]::GetWindowRect($hwnd, [ref]$r)
Write-Output ("target {0}x{1}; final {2}x{3} at ({4},{5}); adjustments {6}" -f `
    $Width, $Height, ($r.R - $r.L), ($r.B - $r.T), $r.L, $r.T, $changed)
