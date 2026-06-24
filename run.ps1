# PowerShell run script for Subway Surfers 3D
Set-Location $PSScriptRoot
Write-Host "Starting Subway Surfers 3D..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" "main.py"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Game exited with an error."
    Read-Host "Press Enter to exit"
}
