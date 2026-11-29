# snap_greenshot.ps1 — снимок экрана игры через Greenshot.
#
# Почему Greenshot: GDI-захват и PrintWindow не берут DirectDraw-поверхность
# (чёрный кадр). Greenshot снимает реальный экран по глобальной клавише
# PrintScreen и пишет PNG в свой OutputFilePath без диалога.
#
# Скрипт НЕ отправляет ничего, кроме PrintScreen: в прошлой сессии «пустая»
# клавиша VK 0 открывала игровое окно "Choice magic" (движок читает raw-ввод).
#
# Параметры: -OutFile <png> [-Desktop <папка вывода Greenshot>] [-Class GX-Class]
param(
    [Parameter(Mandatory = $true)][string]$OutFile,
    [string]$Desktop = (Join-Path $env:USERPROFILE 'Desktop'),
    [string]$Class = 'GX-Class'
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class GLWin {
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int GetClassName(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int cmd);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder sb, int max);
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
    public static string ForegroundInfo() {
        IntPtr h = GetForegroundWindow();
        var sb = new StringBuilder(256);
        GetClassName(h, sb, 256);
        var tb = new StringBuilder(256);
        GetWindowText(h, tb, 256);
        return sb.ToString() + " | " + tb.ToString();
    }
}
"@

$hwnd = [GLWin]::FindByClass($Class)
if ($hwnd -eq [IntPtr]::Zero) { Write-Output 'game window not found'; exit 1 }
[void][GLWin]::ShowWindow($hwnd, 9)     # SW_RESTORE
[void][GLWin]::SetForegroundWindow($hwnd)
Start-Sleep -Milliseconds 500

$before = Get-ChildItem $Desktop -Filter '*.png' -ErrorAction SilentlyContinue |
          Sort-Object LastWriteTime | Select-Object -Last 1
$beforeName = if ($before) { $before.Name } else { '' }

[System.Windows.Forms.SendKeys]::SendWait('{PRTSC}')
Start-Sleep -Seconds 3

$after = Get-ChildItem $Desktop -Filter '*.png' -ErrorAction SilentlyContinue |
         Sort-Object LastWriteTime | Select-Object -Last 1
if (-not $after -or $after.Name -eq $beforeName) {
    Write-Output 'no new screenshot (Greenshot running with PrintScreen hotkey?)'
    exit 1
}
$dir = Split-Path -Parent $OutFile
if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
Copy-Item $after.FullName $OutFile -Force
Write-Output ("foreground: {0}" -f [GLWin]::ForegroundInfo())
Write-Output ("copied {0} -> {1}" -f $after.Name, $OutFile)
