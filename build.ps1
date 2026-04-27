param(
  [switch]$Clean
)

$ErrorActionPreference = "Stop"

if ($Clean) {
  Remove-Item -Recurse -Force -ErrorAction SilentlyContinue build, dist, *.spec
}

python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m PyInstaller `
  --name mcp-manager `
  --onefile `
  --windowed `
  --collect-data mcp_installer `
  mcp_installer_launcher.py

python -m PyInstaller `
  --name mcp-manager-cli `
  --onefile `
  --console `
  --collect-data mcp_installer `
  mcp_installer_launcher.py

Write-Host "Built dist\mcp-manager.exe"
Write-Host "Built dist\mcp-manager-cli.exe"
