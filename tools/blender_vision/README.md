# `blender-vision` — 3D Visual Feedback Tool for Arena.ai Agent Mode

`blender-vision` lets **Arena.ai Agent Mode** (and any multimodal coding agent) **visually see and inspect the 3D models it builds by code in Blender** inside a headless CPU-only Linux sandbox — without needing a GPU, monitor, or X11 server.

It executes Blender Python (`bpy`) scripts or opens `.blend` / `.glb` / `.gltf` / `.obj` / `.stl` / `.ply` / `.fbx` models headlessly using **Cycles CPU**, auto-frames tight perspective & orthographic cameras around the evaluated geometry, renders a **Vision-LLM-optimized annotated contact sheet PNG**, and runs **automated 3D geometry sanity diagnostics**.

---

## Why This Exists (Headless Sandbox Engineering)

Building Blender models inside cloud sandboxes (like Arena.ai's 2 vCPU / ~2 GB RAM Debian Linux E2B sandbox) hits several classic failure modes that `blender-vision` solves out of the box:

| Sandbox Problem | How `blender-vision` Solves It |
|---|---|
| No GPU / no display server (EEVEE Next hangs on software Mesa OpenGL) | Uses pure headless **Cycles CPU** (`use_persistent_data=True`), requiring zero X11/Xvfb/GPU and staying well within 2 GB RAM (~340–680 MB peak RSS) |
| Debian Blender builds omit OpenImageDenoise (crashes if `use_denoising=True`) | Auto-probes `cycles.denoiser` enum items at runtime and safely disables denoising when unavailable |
| Agent forgets camera/lights or uses odd model scale (2cm vs 50m) | Evaluates modifier stacks via `depsgraph`, computes tight screen-space projection framing (~78% fill), and adds scale-invariant 3-point studio lighting (`energy ∝ radius²`) |
| Vision LLM can't tell which way is `+X`/`+Y`/`+Z` or whether parts float | Renders a procedural metric **Z=0 ground grid** (Red `+X`, Green `+Y`, soft contact shadows) + draws an exact **projected 3D RGB XYZ axis triad** in every panel |
| Agent forgets to delete Blender's startup `Cube` | Automatically detects and hides an untouched startup `Cube` when the script creates new geometry |
| Silent 3D bugs (floating limbs, inverted normals, negative scale, missing materials) | Runs `bmesh` + AABB gap diagnostics and surfaces actionable fix hints both in JSON/stdout and in the contact sheet footer |

---

## Quick Start (Inside Arena.ai Agent Mode Sandbox)

### 1. Bootstrap Blender + CLI (one command)
```bash
cd /home/user/blender_vision
./setup_sandbox.sh
```
*(In fresh Arena sandbox turns where `apt` packages reset, re-run `./setup_sandbox.sh` — it installs Blender 4.3 in ~35s and verifies readiness via `blender-vision doctor`.)*

### 2. Render a Blender Python Script into Multi-Angle Screenshots
```bash
# Fast 2×2 quad (ISO 3/4 + Orthographic Front, Right, Top)
blender-vision render examples/retro_robot.py --preset quad

# Thorough 3×2 inspection sheet (ISO Front, ISO Back, Front, Right, Top, Wireframe)
blender-vision render examples/retro_robot.py --preset inspect --export-glb robot.glb

# Closeup focus on a specific part with Clay AO + Wireframe on dark backdrop
blender-vision render examples/retro_robot.py --preset clay_wire --focus "Head*" --bg dark

# Fast geometry-only sanity check (no render, ~1.5s)
blender-vision inspect examples/broken_chair.py

# Before / After visual diff between two iterations
blender-vision compare renders/broken_chair/contact_sheet.png renders/fixed_chair/contact_sheet.png -o renders/diff.png
```

Then in Arena.ai Agent Mode, simply call **`read_file`** on `renders/<name>/contact_sheet.png` to inspect the rendered screenshots directly with vision!

---

## Integration Modes

`blender-vision` works in **three** ways depending on how you integrate it with Arena.ai Agent Mode:

### 1. Direct Sandbox CLI (works in Arena.ai Agent Mode today)
Run `blender-vision render my_model.py` via `bash`, then call `read_file` on `contact_sheet.png`. See [`AGENT_INSTRUCTIONS.md`](./AGENT_INSTRUCTIONS.md) for a drop-in prompt snippet.

### 2. Native Agent Mode Tool Schema + Python Executor (`blender_vision/agent_tool.py`)
For embedding `render_blender_model`, `inspect_3d_scene`, and `compare_3d_renders` directly into an agent harness (Arena.ai, OpenAI, Anthropic, or Gemini tool calling):

```bash
# Print tool JSON declarations in your host's schema format
blender-vision schema --format arena
blender-vision schema --format openai
blender-vision schema --format anthropic
blender-vision schema --format mcp
```

```python
from blender_vision import get_tool_schemas, execute_tool_call

schemas = get_tool_schemas("arena")
result = execute_tool_call(
    "render_blender_model",
    {
        "source": "examples/retro_robot.py",
        "preset": "inspect",
        "samples": 24,
    },
    include_base64=True,  # returns contact_sheet_path + base64 PNG + structured diagnostics
)
```

### 3. Zero-Dependency MCP Server (`blender_vision/mcp_server.py`)
Connect any MCP-compatible agent client over stdio — returns real multimodal MCP `image` (PNG base64) + `text` content blocks:

```json
{
  "mcpServers": {
    "blender-vision": {
      "command": "blender-vision",
      "args": ["mcp"]
    }
  }
}
```

---

## View Presets & Shading Modes

| Preset (`--preset`) | Layout | Views Included |
|---|---|---|
| `quad` *(default)* | 2×2 | `iso_front`, `front`, `right`, `top` |
| `inspect` | 3×2 | `iso_front`, `iso_back`, `front`, `right`, `top`, `wireframe` |
| `turntable` | 3×2 | 360° orbit every 60° at 22° elevation |
| `ortho6` | 3×2 | Orthographic `front`, `back`, `left`, `right`, `top`, `bottom` |
| `clay_wire` | 2×2 | `iso_front`, `clay` (Cycles AO), `wireframe`, `top` |
| `hero` | 1×1 | Single 768×768 beauty shot (`iso_front`, 36 samples) |

**Custom views (`--views`)**: Mix named views and arbitrary `azimuth:elevation[:style]` angles, e.g.:
```bash
blender-vision render model.py --views "iso_front,front,back,detail=25:10:clay,wireframe"
```

**Shading modes (`--mode`)**:
- `studio` *(default)* — preserves model materials + auto 3-point softbox lighting + Z=0 metric grid
- `clay` — Cycles Ambient Occlusion matte clay override (ideal for checking silhouettes & bevels)
- `wireframe` — pixel-width topological wireframe overlay in pure headless Cycles CPU
- `scene` — renders using the script's own lights & world (with auto fallback warning if no lights exist)

---

## Benchmarks (Measured Live in Arena.ai E2B Sandbox)

Environment: Debian 13 (Trixie), Blender 4.3.2, 2 vCPU, 1,983 MB RAM, no GPU:

| Task | Resolution / Samples | Time | Peak RAM |
|---|---|---|---|
| `inspect` (geometry diagnostics only) | — | ~1.5s | ~180 MB |
| `quad` 4-view (`broken_chair.py`, 768 tris) | 512×512 · 20 spp | ~15.9s | 638 MB |
| `inspect` 6-view (`retro_robot.py`, 15,816 tris, 58 objs) | 512×512 · 24 spp | ~32.0s | 672 MB |
| `clay_wire` 4-view focused closeup (`--focus Head*`) | 512×512 · 20 spp | ~28.4s | 650 MB |

---

## Running the Automated Test Suite
```bash
python3 -m unittest discover -s tests -v
```
