# Build the Windows desktop app (.exe folder) — run from project root in PowerShell:
#   powershell -ExecutionPolicy Bypass -File scripts\build_desktop.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..

python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller pywebview
python -m PyInstaller football_intelligence.spec --noconfirm --clean

Write-Host ""
Write-Host "Built: dist\FootballIntelligence\FootballIntelligence.exe"
Write-Host "Zip the whole dist\FootballIntelligence folder to share it (it needs all files next to the .exe)."
