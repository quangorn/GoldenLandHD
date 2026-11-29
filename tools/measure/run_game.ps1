# run_game.ps1 — запуск GoldenLand.exe, ожидание окна и выравнивание размера.
#
# Почему нужен форс размера: DDrawCompat в borderless делает окно по рабочей
# области (на 4K с видимым таскбаром это 3840x2050), а кадр игры — 3840x2160.
# Нижние ~110 px кадра (вся нижняя панель) остаются за пределами окна.
# force_window.ps1 возвращает окну полный размер экрана (кадр ложится 1:1).
#
# Параметры:
#   -GameDir <папка игры>  обязательный
#   -WaitSeconds 13        сколько ждать появления окна
#   -NoForce               не выравнивать размер окна
param(
    [Parameter(Mandatory = $true)][string]$GameDir,
    [int]$WaitSeconds = 13,
    [switch]$NoForce
)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $GameDir 'GoldenLand.exe'
if (-not (Test-Path $exe)) { throw "not found: $exe" }
Start-Process -FilePath $exe -WorkingDirectory $GameDir
Start-Sleep -Seconds $WaitSeconds
$proc = Get-Process -Name GoldenLand -ErrorAction SilentlyContinue
if (-not $proc) { Write-Output 'no process'; exit 1 }
$proc | ForEach-Object { Write-Output ("pid={0} hwnd={1}" -f $_.Id, $_.MainWindowHandle) }

if (-not $NoForce) {
    $force = Join-Path $PSScriptRoot 'force_window.ps1'
    if (Test-Path $force) {
        & powershell -NoProfile -ExecutionPolicy Bypass -File $force -Seconds 4
    }
}
