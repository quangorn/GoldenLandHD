# kill_game.ps1 — закрыть GoldenLand.exe (игра держит client.dll и *.pak,
# поэтому без этого не пишутся ни патчи, ни паки).
$procs = Get-Process -Name GoldenLand -ErrorAction SilentlyContinue
if (-not $procs) { Write-Output 'no GoldenLand process'; exit 0 }
$procs | ForEach-Object {
    Write-Output ("killing pid {0}" -f $_.Id)
    Stop-Process -Id $_.Id -Force
}
Start-Sleep -Milliseconds 500
if (Get-Process -Name GoldenLand -ErrorAction SilentlyContinue) {
    Write-Output 'still running'; exit 1
}
Write-Output 'all closed'
