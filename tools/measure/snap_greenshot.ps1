# snap_greenshot.ps1 — снимок экрана игры через Greenshot.
#
# Зачем Greenshot: GDI-захват и PrintWindow не берут DirectDraw-поверхность
# (чёрный кадр), а Greenshot снимает реальный экран по глобальной клавише
# PrintScreen и пишет PNG в свой OutputFilePath без диалога.
#
# Важно: скрипт НЕ отправляет никаких клавиш кроме PrintScreen. В прошлой
# сессии "пустой" keybd_event VK 0 открывал игровое окно "Choice magic"
# (движок читает raw-ввод и трактовал его как хоткей).
#
# Параметры: -OutFile <куда положить png> -Desktop <папка вывода Greenshot>
param(
    [Parameter(Mandatory = $true)][string]$OutFile,
    [string]$Desktop = (Join-Path $env:USERPROFILE 'Desktop')
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms

function Find-GameWindow {
    $script:found = [IntPtr]::Zero
    $cb = [System.Windows.Forms.NativeWindowCallback]{
        param($hWnd, $lParam)
        $sb = New-Object System.Text.StringBuilder 256
        [void][Win32]::GetClassName($hWnd, $sb, 256)
        if ($sb.ToString() -eq 'GX-Class') { $script:found = $hWnd; return $false }
        return $true
    }
    # EnumWindows через P/Invoke: класс окна движка — GX-Class (FindWindow
    # по классу без заголовка возвращает 0, поэтому перебор).
    [void][Win32]::EnumWindows($cb, [IntPtr]::Zero)
    return $script:found
}

Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Win32 {
    [DllImport("user32.dll")] public static extern bool EnumWindows(Delegate cb, IntPtr lParam);
    [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int GetClassName(IntPtr hWnd, System.Text.StringBuilder sb, int max);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int cmd);
}
"@

$hwnd = Find-GameWindow
if ($hwnd -eq [IntPtr]::Zero) { Write-Output 'game window not found'; exit 1 }
[void][Win32]::ShowWindow($hwnd, 9)   # SW_RESTORE
[void][Win32]::SetForegroundWindow($hwnd)
Start-Sleep -Milliseconds 400

$before = @(Get-ChildItem $Desktop -Filter '*.png' -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime | Select-Object -Last 1)
$beforeName = if ($before.Count) { $before[0].Name } else { '' }

# PrintScreen (VK 0x2C, extended scancode 0x37) — глобальная клавиша Greenshot.
[System.Windows.Forms.SendKeys]::SendWait('{PRTSC}')
Start-Sleep -Seconds 3

$after = Get-ChildItem $Desktop -Filter '*.png' -ErrorAction SilentlyContinue |
         Sort-Object LastWriteTime | Select-Object -Last 1
if (-not $after -or $after.Name -eq $beforeName) {
    Write-Output 'no new screenshot (is Greenshot running with PrintScreen hotkey?)'
    exit 1
}
Copy-Item $after.FullName $OutFile -Force
Write-Output ("copied {0} -> {1}" -f $after.Name, $OutFile)
