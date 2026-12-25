# 3d-Human / Humanoit - PowerShell starter for Windows (works in the
# built-in Windows PowerShell 5.1; no && needed).
# Runs, in order: npm ci, npm run setup:local, npm run dev.
# During setup: press Enter for the default folder, review the Epic
# terms, then type: I agree
#
# If Windows blocks this downloaded script, run instead:
#   powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1
# or just double-click run-local.cmd.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    throw 'Node.js was not found. Install Node.js 22.12 or newer from https://nodejs.org/ (tick "Add to PATH"), then run this again.'
}
$version = (node -v) -replace '^v', ''
$major = [int]($version.Split('.')[0])
if ($major -lt 22) {
    throw "Node.js 22.12 or newer is required (yours: $(node -v)). Install a current LTS from https://nodejs.org/ and run this again."
}

Write-Host "`n[1/3] Installing dependencies (npm ci) - first time only, a few seconds..."
npm ci
if ($LASTEXITCODE -ne 0) { throw "npm ci failed (exit code $LASTEXITCODE). See message above." }

Write-Host "`n[2/3] Downloading the character pack (npm run setup:local) - about 83 MB..."
npm run setup:local
if ($LASTEXITCODE -ne 0) { throw "npm run setup:local failed (exit code $LASTEXITCODE). See message above." }

Write-Host "`n[3/3] Starting the editor. Open http://localhost:5848/ in desktop Chrome or Edge, then choose New Project."
Write-Host 'Leave this window open. Press Ctrl+C to stop the editor.'
npm run dev
if ($LASTEXITCODE -ne 0) { throw "npm run dev failed (exit code $LASTEXITCODE). See message above." }
Write-Host "`nEditor stopped."
