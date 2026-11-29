# run_game.ps1 — запуск GoldenLand.exe и ожидание окна.
# Параметры: -GameDir <папка игры> -WaitSeconds <сколько ждать>
# Печатает pid. Игру после замеров закрывать: tools/measure/kill_game.ps1.
param(
    [Parameter(Mandatory = $true)][string]$GameDir,
    [int]$WaitSeconds = 13
)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $GameDir 'GoldenLand.exe'
if (-not (Test-Path $exe)) { throw "not found: $exe" }
Start-Process -FilePath $exe -WorkingDirectory $GameDir
Start-Sleep -Seconds $WaitSeconds
$proc = Get-Process -Name GoldenLand -ErrorAction SilentlyContinue
if (-not $proc) { Write-Output 'no process'; exit 1 }
$proc | ForEach-Object { Write-Output ("pid={0} hwnd={1}" -f $_.Id, $_.MainWindowHandle) }
