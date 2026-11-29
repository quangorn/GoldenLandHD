# input.ps1 — синтетический ввод в окно игры (для проверки интерфейса).
#
# ВАЖНО: движок читает ввод через DirectInput (raw). Раньше было отмечено, что
# SetCursorPos+mouse_event до него не доходят; SendInput с абсолютными
# координатами проверяем заново — результат фиксируем в docs/PITFALLS.md.
# Клавиши через SendKeys у движка проходят (так работала консоль).
#
# Примеры:
#   input.ps1 -Key i                 # нажать и отпустить 'i'
#   input.ps1 -Key "{ESC}"           # спецклавиша в синтаксисе SendKeys
#   input.ps1 -Move 1920 1080        # навести мышь (абсолютные координаты экрана)
#   input.ps1 -Click 1920 1080 left  # клик в точке
#   input.ps1 -Click 900 700 right 2 # двойной правый клик
param(
    [string]$Key,
    [string[]]$Scan,
    [int[]]$Move,
    [int[]]$Click,
    [ValidateSet('left', 'right', 'middle')][string]$Button = 'left',
    [int]$Times = 1,
    [int]$Pause = 120,
    [int]$HoldMs = 60,
    [string]$Class = 'GX-Class'
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class GLIn {
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int GetClassName(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int cmd);
    [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr hWnd, ref POINT p);
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hWnd, out RECT r);
    [DllImport("user32.dll")] public static extern int GetSystemMetrics(int i);
    [DllImport("user32.dll", SetLastError=true)]
    public static extern uint SendInput(uint n, INPUT[] inputs, int size);
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk, wScan; public uint dwFlags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Explicit)] public struct U { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
    [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public U u; }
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
    public static void MouseAbs(int x, int y, uint flags) {
        int sw = GetSystemMetrics(0), sh = GetSystemMetrics(1);
        var inp = new INPUT[1];
        inp[0].type = 0;
        inp[0].u.mi.dx = (int)Math.Round((x + 1) * 65535.0 / (sw + 1));
        inp[0].u.mi.dy = (int)Math.Round((y + 1) * 65535.0 / (sh + 1));
        inp[0].u.mi.dwFlags = flags | 0x8000 /*ABSOLUTE*/ | 0x4000 /*MOVE*/;
        SendInput(1, inp, Marshal.SizeOf(typeof(INPUT)));
    }
    public static void MouseRaw(int dx, int dy) {
        var inp = new INPUT[1];
        inp[0].type = 0;
        inp[0].u.mi.dx = dx; inp[0].u.mi.dy = dy;
        inp[0].u.mi.dwFlags = 0x0001; // MOVE (relative)
        SendInput(1, inp, Marshal.SizeOf(typeof(INPUT)));
    }
    public static void Button(uint downFlag, uint upFlag, bool down) {
        var inp = new INPUT[1];
        inp[0].type = 0;
        inp[0].u.mi.dwFlags = down ? downFlag : upFlag;
        SendInput(1, inp, Marshal.SizeOf(typeof(INPUT)));
    }
    // Клавиша по скан-коду: DirectInput (его читает движок) видит именно
    // скан-коды, а не виртуальные коды, поэтому KEYEVENTF_SCANCODE обязателен.
    public static void KeyScan(ushort scan, ushort vk, bool up) {
        var inp = new INPUT[1];
        inp[0].type = 1;
        inp[0].u.ki.wScan = scan;
        inp[0].u.ki.wVk = vk;
        inp[0].u.ki.dwFlags = 0x0008 | (up ? 0x0002u : 0u);
        SendInput(1, inp, Marshal.SizeOf(typeof(INPUT)));
    }
    public static void KeyVirt(ushort vk, bool up) {
        var inp = new INPUT[1];
        inp[0].type = 1;
        inp[0].u.ki.wVk = vk;
        inp[0].u.ki.dwFlags = up ? 0x0002u : 0u;
        SendInput(1, inp, Marshal.SizeOf(typeof(INPUT)));
    }
    public static void TypeText(string s) {
        foreach (char c in s) {
            ushort vk = (ushort)Char.ToUpper(c);
            KeyVirt(vk, false); KeyVirt(vk, true);
            System.Threading.Thread.Sleep(30);
        }
    }
}
"@

$hwnd = [GLIn]::FindByClass($Class)
if ($hwnd -eq [IntPtr]::Zero) { Write-Output 'game window not found'; exit 1 }
[void][GLIn]::ShowWindow($hwnd, 9)
[void][GLIn]::SetForegroundWindow($hwnd)
Start-Sleep -Milliseconds 400

if ($Move) {
    for ($i = 0; $i -lt $Times; $i++) {
        [GLIn]::MouseAbs($Move[0], $Move[1], 0)
        Start-Sleep -Milliseconds $Pause
    }
    Write-Output ("moved to {0},{1}" -f $Move[0], $Move[1])
}

if ($Click) {
    $down = switch ($Button) { 'left' { 0x0002 } 'right' { 0x0008 } 'middle' { 0x0020 } }
    $up = switch ($Button) { 'left' { 0x0004 } 'right' { 0x0010 } 'middle' { 0x0040 } }
    [GLIn]::MouseAbs($Click[0], $Click[1], 0)
    Start-Sleep -Milliseconds 150
    for ($i = 0; $i -lt $Times; $i++) {
        [GLIn]::Button($down, $up, $true)
        Start-Sleep -Milliseconds 60
        [GLIn]::Button($down, $up, $false)
        Start-Sleep -Milliseconds $Pause
    }
    Write-Output ("clicked {0} at {1},{2} x{3}" -f $Button, $Click[0], $Click[1], $Times)
}

if ($Scan) {
    foreach ($s in $Scan) {
        $scanCode = [Convert]::ToUInt16($s, 16)
        for ($i = 0; $i -lt $Times; $i++) {
            [GLIn]::KeyScan($scanCode, 0, $false)
            Start-Sleep -Milliseconds $HoldMs
            [GLIn]::KeyScan($scanCode, 0, $true)
            Start-Sleep -Milliseconds $Pause
        }
        Write-Output ("scan 0x{0:x2} x{1}" -f $scanCode, $Times)
    }
}

if ($Key) {
    for ($i = 0; $i -lt $Times; $i++) {
        [System.Windows.Forms.SendKeys]::SendWait($Key)
        Start-Sleep -Milliseconds $Pause
    }
    Write-Output ("key {0} x{1}" -f $Key, $Times)
}
