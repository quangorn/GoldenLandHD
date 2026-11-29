# windows_list.ps1 — все окна процесса игры (класс, заголовок, прямоугольник).
#
# Нужно, чтобы отличить окно, нарисованное движком на DirectDraw-поверхности,
# от настоящего Win32-окна (GDI): последнее видно как серая заливка со
# стандартным крестиком и скроллбаром и ведёт себя как обычное окно.
#
# Параметры: -ProcessId <pid> (по умолчанию — первый процесс GoldenLand)
param([int]$ProcessId = 0)
$ErrorActionPreference = 'Stop'
if ($ProcessId -le 0) {
    $p = Get-Process -Name GoldenLand -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $p) { Write-Output 'GoldenLand not running'; exit 1 }
    $ProcessId = $p.Id
}
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class GLWindows {
    [DllImport("shcore.dll")] public static extern int SetProcessDpiAwareness(int a);
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr hWnd, EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int GetClassName(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT r);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern IntPtr GetParent(IntPtr hWnd);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
}
"@
[void][GLWindows]::SetProcessDpiAwareness(2)

$script:rows = @()
$cb = [GLWindows+EnumProc]{
    param($h, $l)
    $procId = 0
    [void][GLWindows]::GetWindowThreadProcessId($h, [ref]$procId)
    if ($procId -eq $ProcessId) {
        $cls = New-Object System.Text.StringBuilder 256
        [void][GLWindows]::GetClassName($h, $cls, 256)
        $txt = New-Object System.Text.StringBuilder 256
        [void][GLWindows]::GetWindowText($h, $txt, 256)
        $r = New-Object GLWindows+RECT
        [void][GLWindows]::GetWindowRect($h, [ref]$r)
        $script:rows += [pscustomobject]@{
            Hwnd   = $h
            Class  = $cls.ToString()
            Title  = $txt.ToString()
            Visible = [GLWindows]::IsWindowVisible($h)
            X = $r.L; Y = $r.T; W = ($r.R - $r.L); H = ($r.B - $r.T)
        }
    }
    return $true
}
[void][GLWindows]::EnumWindows($cb, [IntPtr]::Zero)

Write-Output ("process {0}: {1} windows" -f $ProcessId, $script:rows.Count)
foreach ($w in $script:rows) {
    Write-Output ("  {0,-9} vis={1,-5} {2,-18} {3}x{4} at {5},{6}  '{7}'" -f `
        $w.Hwnd, $w.Visible, $w.Class, $w.W, $w.H, $w.X, $w.Y, $w.Title)
    # дочерние окна: движок создаёт часть интерфейса как настоящие Win32-окна
    # (например, окно диалога — серая заливка со скроллбаром и крестиком).
    $childCb = [GLWindows+EnumProc]{
        param($ch, $l2)
        $cls2 = New-Object System.Text.StringBuilder 256
        [void][GLWindows]::GetClassName($ch, $cls2, 256)
        $txt2 = New-Object System.Text.StringBuilder 256
        [void][GLWindows]::GetWindowText($ch, $txt2, 256)
        $r2 = New-Object GLWindows+RECT
        [void][GLWindows]::GetWindowRect($ch, [ref]$r2)
        Write-Output ("      child {0,-9} vis={1,-5} {2,-24} {3}x{4} at {5},{6}  '{7}'" -f `
            $ch, [GLWindows]::IsWindowVisible($ch), $cls2.ToString(), `
            ($r2.R - $r2.L), ($r2.B - $r2.T), $r2.L, $r2.T, $txt2.ToString())
        return $true
    }
    [void][GLWindows]::EnumChildWindows($w.Hwnd, $childCb, [IntPtr]::Zero)
}
