# EMBERFALL local Windows build (same steps as CI, minus the cloud)
# Run from the repo root:
#   powershell -ExecutionPolicy Bypass -File .\build.ps1
# Optional: add -Smoke and/or -Shots to also run the test passes.
# If Godot isn't on PATH: .\build.ps1 -Godot "C:\path\to\godot.windows.editor.x86_64.exe"
param(
    [string]$Godot = "",
    [switch]$Smoke,
    [switch]$Shots
)

$ErrorActionPreference = "Stop"
if ($PSScriptRoot) { Set-Location $PSScriptRoot }   # when run as a file
if (-not (Test-Path "project.godot")) {
    throw "Run this from the repo root (where project.godot lives)."
}

# --- 1. Locate the Godot 4.5 editor -----------------------------------------
if (-not $Godot) {
    $names = "godot.windows.editor.x86_64.exe", "Godot*_win64.exe", "godot.exe"
    $hit = Get-Command $names -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($hit) { $Godot = $hit.Source }
}
if (-not $Godot -or -not (Test-Path $Godot)) {
    $steam = "C:\Program Files (x86)\Steam\steamapps\common\Godot Engine\godot.windows.editor.x86_64.exe"
    if (Test-Path $steam) { $Godot = $steam }
}
if (-not $Godot -or -not (Test-Path $Godot)) {
    throw "Godot 4.5 editor not found. Install Godot 4.5.x, add it to PATH, or pass -Godot <path to godot.windows.editor.x86_64.exe>."
}
# The GUI-subsystem editor exe returns immediately while Godot keeps running
# detached, which breaks the waits below; prefer the _console.exe sibling.
$consoleExe = $Godot -replace '\.exe$', '_console.exe'
if (Test-Path $consoleExe) { $Godot = $consoleExe }
Write-Host "Godot: $Godot"
$ver = (& $Godot --version | Out-String).Trim()
Write-Host "Version: $ver"
if ($ver -notmatch "^4\.5\.") {
    Write-Host "WARNING: this project is verified on Godot 4.5.x. Terrain3D v1.1.0's DLL was built against 4.6+; it usually still loads on newer 4.x, but if the import below shows terrain/GDExtension errors, switch to 4.5.x."
}

# --- 2. Terrain3D addon (v1.1.0-stable), only if missing --------------------
$dll = "addons\terrain_3d\bin\libterrain.windows.release.x86_64.dll"
if (-not (Test-Path $dll)) {
    Write-Host "Fetching Terrain3D v1.1.0-stable..."
    $zip = Join-Path $env:TEMP "Terrain3D_v1.1.0-stable.zip"
    $tmp = Join-Path $env:TEMP "t3d-extract"
    Invoke-WebRequest "https://github.com/TokisanGames/Terrain3D/releases/download/v1.1.0-stable/Terrain3D_v1.1.0-stable.zip" -OutFile $zip
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    Expand-Archive $zip -DestinationPath $tmp -Force
    $gd = Get-ChildItem $tmp -Recurse -Filter *.gdextension | Select-Object -First 1
    if (-not $gd) { throw "No .gdextension found in the Terrain3D zip." }
    New-Item -ItemType Directory -Force addons | Out-Null
    if (Test-Path "addons\terrain_3d") { Remove-Item "addons\terrain_3d" -Recurse -Force }
    Copy-Item (Split-Path $gd.FullName) "addons\terrain_3d" -Recurse
    Write-Host "Terrain3D installed to addons\terrain_3d"
}

# --- 3. Import project -------------------------------------------------------
Write-Host "Importing project..."
& $Godot --headless --import --quit
$deadline = (Get-Date).AddSeconds(90)
while (-not (Test-Path ".godot\imported") -and (Get-Date) -lt $deadline) { Start-Sleep -Seconds 2 }
if (-not (Test-Path ".godot\imported")) { throw "Import failed - see errors above." }

# --- 4. Export templates must be installed (one-time, in the editor) -------- 
$tplExe = Get-ChildItem (Join-Path $env:APPDATA "Godot\export_templates") -Recurse -Filter "windows_debug_x86_64.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $tplExe) {
    throw "No export templates found under $env:APPDATA\Godot\export_templates.`nOpen Godot once -> Editor -> Manage Export Templates -> Download and Install, then re-run."
}

# --- 5. Export Windows build --------------------------------------------------
New-Item -ItemType Directory -Force dist | Out-Null
# Remove any stale exe first: otherwise the existence check below can pass on
# the OLD build if this export fails (e.g. game still running/locking the file).
if (Test-Path "dist\EMBERFALL.exe") { Remove-Item "dist\EMBERFALL.exe" -Force }
Write-Host "Exporting dist\EMBERFALL.exe ..."
& $Godot --headless --export-release "Windows Desktop" "dist\EMBERFALL.exe"
$deadline = (Get-Date).AddSeconds(180)
while (-not (Test-Path "dist\EMBERFALL.exe") -and (Get-Date) -lt $deadline) { Start-Sleep -Seconds 2 }
if (-not (Test-Path "dist\EMBERFALL.exe")) { throw "Export failed - see errors above." }
Write-Host "Build done: dist\EMBERFALL.exe (Terrain3D dll lands alongside it)"
Get-Item "dist\EMBERFALL.exe" | Select-Object Length, LastWriteTime | Format-List

# --- 6. Optional: headless combat smoke test ---------------------------------
if ($Smoke) {
    Write-Host "Running smoke test..."
    & ".\dist\EMBERFALL.exe" --headless -- --smoke-test
    Get-Content "dist\smoke_result.txt" -ErrorAction SilentlyContinue
}

# --- 7. Optional: screenshots (a window opens briefly) ------------------------
if ($Shots) {
    Write-Host "Capturing screenshots to dist\shots\ ..."
    & ".\dist\EMBERFALL.exe" --rendering-driver opengl3 -- --shots
    Write-Host "Screenshots: dist\shots\"
}
