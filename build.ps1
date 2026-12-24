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
    $names = "godot.windows.editor.x86_64.exe", "Godot_v4.5-stable_win64.exe", "godot.exe"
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
Write-Host "Godot: $Godot"
& $Godot --version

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
if (-not (Test-Path ".godot\imported")) { throw "Import failed - see errors above." }

# --- 4. Export templates must be installed (one-time, in the editor) -------- 
$tpl = Join-Path $env:APPDATA "Godot\export_templates\4.5.stable"
if (-not (Test-Path "$tpl\windows_debug_x86_64.exe")) {
    throw "Export templates for 4.5.stable not found in $tpl.`nOpen Godot once -> Editor -> Manage Export Templates -> Download and Install, then re-run."
}

# --- 5. Export Windows build --------------------------------------------------
New-Item -ItemType Directory -Force dist | Out-Null
Write-Host "Exporting dist\EMBERFALL.exe ..."
& $Godot --headless --export-release "Windows Desktop" "dist\EMBERFALL.exe"
if (-not (Test-Path "dist\EMBERFALL.exe")) { throw "Export failed - see errors above." }
Write-Host "Build done: dist\EMBERFALL.exe (Terrain3D dll lands alongside it)"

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
