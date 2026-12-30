#!/usr/bin/env bash
# setup_sandbox.sh — One-command bootstrap for Arena.ai Agent Mode sandboxes.
# Installs headless Blender (and optional Xvfb for Workbench engine) and installs
# the `blender-vision` CLI in editable mode.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[blender-vision] Checking sandbox environment..."

if ! command -v blender >/dev/null 2>&1; then
    echo "[blender-vision] Blender not found. Installing via apt-get..."
    if command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
        sudo apt-get update -qq
        sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends blender
    elif [ "$(id -u)" -eq 0 ]; then
        apt-get update -qq
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends blender
    else
        echo "[blender-vision] ERROR: Need root/sudo to install blender via apt-get." >&2
        echo "[blender-vision] Alternatively download portable Blender from https://download.blender.org/release/ and set BLENDER_PATH." >&2
        exit 1
    fi
else
    echo "[blender-vision] Found $(blender --version | head -n 1)"
fi

if ! python3 -c "import PIL" 2>/dev/null; then
    echo "[blender-vision] Installing Pillow..."
    python3 -m pip install -q Pillow
fi

echo "[blender-vision] Installing blender-vision package (editable)..."
python3 -m pip install -q --no-build-isolation --no-deps -e "$SCRIPT_DIR" 2>/dev/null \
    || python3 -m pip install -q --no-deps -e "$SCRIPT_DIR" 2>/dev/null \
    || true

echo "[blender-vision] Running environment doctor..."
PYTHONPATH="$SCRIPT_DIR:${PYTHONPATH:-}" python3 -m blender_vision doctor
