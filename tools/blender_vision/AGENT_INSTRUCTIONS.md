# Arena.ai Agent Mode Instructions: 3D Visual Feedback Loop with `blender-vision`

Paste or load these instructions into an Arena.ai Agent Mode session whenever you ask the agent to build 3D models in Blender by code.

---

## Visual Feedback Workflow for Blender 3D Modeling

Never build a 3D model "blind". Whenever you write or edit Blender Python (`bpy`) code in the sandbox, follow this iterative loop:

### 1. Ensure Environment Ready (once per fresh sandbox)
```bash
command -v blender-vision >/dev/null || ./blender_vision/setup_sandbox.sh
blender-vision doctor
```

### 2. Build → Render → Look (`read_file`) → Fix
1. Write your Blender model script (e.g., `model.py`) with:
   - Front of the model facing `-Y` (`+X` right, `+Z` up)
   - Bottom resting cleanly at `Z = 0.0`
   - Positive applied scales (`bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)`)
   - Explicit Principled BSDF materials on every mesh
2. Render a multi-angle inspection contact sheet via `bash`:
   ```bash
   # Fast 2x2 draft during iteration (ISO 3/4 + Orthographic Front, Right, Top)
   blender-vision render model.py --preset quad --samples 20 -o renders/v1

   # Thorough 3x2 check including back & topological wireframe
   blender-vision render model.py --preset inspect --samples 24 -o renders/v2
   ```
3. **Inspect the screenshot with `read_file`**:
   Call `read_file` on `renders/v1/contact_sheet.png`.
   Check:
   - The **RGB XYZ axis triad** in each panel (`Red = +X`, `Green = +Y`, `Blue = +Z`)
   - The **Z=0 metric ground grid** (is the model sitting flush on the floor, floating, or sunk?)
   - All **Diagnostics warnings** in the terminal output and footer bar (`DETACHED_FLOATING_PARTS`, `MISSING_MATERIALS`, `NEGATIVE_SCALE`, `INVERTED_NORMALS`, `FLOATING_ABOVE_GROUND`)
   - Silhouette, proportions, joints, intersections, and materials across all angles
4. Zoom in on tricky details when needed:
   ```bash
   blender-vision render model.py --focus "*Head*" --preset clay_wire --bg dark -o renders/head_detail
   ```
5. After editing `model.py`, re-render and optionally generate a visual diff to verify your fix:
   ```bash
   blender-vision render model.py --preset quad --samples 20 -o renders/v2
   blender-vision compare renders/v1/contact_sheet.png renders/v2/contact_sheet.png -o renders/diff_v1_v2.png
   ```
   Inspect `renders/diff_v1_v2.png` with `read_file`.
6. Once satisfied, export final `.blend` / `.glb` and render a hero beauty shot:
   ```bash
   blender-vision render model.py --preset hero --samples 40 --save-blend model.blend --export-glb model.glb -o renders/final
   ```
   Call `present_file` on the final contact sheet or hero render so the user sees the finished 3D model immediately.
