# Blender Vision — animation inspection extension

`animation_vision.py` adds exact animation frame and fractional-subframe capture, named or numerical azimuth/elevation cameras, tight bone-weighted region framing, optional floor clearance metrics, reusable per-image output, and a JSON report. It uses the existing Blender Vision camera and Cycles studio-lighting harness. Inputs are local GLB files; no upload is performed.

The extension runs with a Python environment containing `bpy`, `numpy`, and Pillow (e.g. `python -m pip install bpy numpy Pillow`), in the project directory beside its `blender_vision` package. It does not install dependencies automatically. The original Blender Vision commands remain unchanged.

```bash
cd /path/to/blender_vision
python animation_vision.py /path/model.glb --clip Walk --frames 3,7,10.5 --views right,front,45:15 --focus 'front_leg_*_l' --ground 0.1668 --ortho --output /home/user/horse_audit/closeup
```

`--frames all` includes integer Blender frames and the exact end subframe. `--frames 0:12:0.5` captures every half-frame. Frame values refer to Blender's scene FPS (`--scene-fps`, default 24), not the original source app's nominal frame numbers. `--focus` matches rig vertex-group names and frames all vertices whose combined group weight reaches `--threshold` (default 0.22); the other geometry remains visible. Explicit `--ground` is the floor in Blender world-space Z; it must be chosen for the model, not assumed zero. JSON ground clearance is a geometric indicator, not proof of hoof contact. `--no-render` performs only the frame-by-frame measurements. Per-frame PNGs retain full resolution; the sheet is an index, not a substitute for close inspection.

Custom angles use the original harness convention: azimuth 0 is -Y looking +Y, 90 is +X looking -X, and elevation 0 is level. No finite set of angles inspects a continuous sphere. Closeups may still be occluded by other limbs.

## Automatic problem targeting

`--strain` calculates the mean, 95th percentile, and maximum relative edge-length change against the undeformed rest mesh, within the selected region. `--rest-bounds=xmin,xmax,ymin,ymax,zmin,zmax` filters that region in rest-world coordinates. `--frames all --step 0.5 --select-worst 3 --separation 2` scans half-frames first, then automatically captures three high-strain frames at least two Blender frames apart, using the requested angles. The complete frame ranking and selected-frame measurements are in `animation_report.json`. A high score is a search hint, not a guarantee of an error: legitimate soft-tissue movement changes edge length. Conversely, rigid but badly positioned feet can have zero strain.

Example used on the horse's front hoof soles:
```bash
python animation_vision.py /home/user/horse_viewer/horse_refined.glb --clip Run --frames all --step .5 \
  --focus 'front_leg_*' --rest-bounds=-1,1,-2,0,-1,0.06 \
  --strain --select-worst 3 --separation 2 --views 90:5,-90:5,0:5,45:15 \
  --ortho --output /home/user/horse_audit/worst_hooves
```

## Full animation capture (all frames × all angles)

For 3D animation review the extension now captures **every frame from a full 360°
set of camera angles** with a constant-scale camera, so motion, silhouette and
ground contact can be judged frame to frame:

```bash
# Every frame of the active/last Action from 8 azimuths at 15 deg elevation
python animation_vision.py neymar_stepovers.glb --orbit 8 --elevations 15 \
  --scene-fps 30 --ground 0 --size 320 --samples 6 --output audit/full_360

# Exhaustive angle coverage (8 azimuths x 3 elevations + top + bottom = 26 angles)
python animation_vision.py neymar_stepovers.blend --views all_angles --frames all \
  --size 320 --samples 6 --output audit/all_angles
```

New options:

| Option | Meaning |
|---|---|
| `--orbit N` | N evenly spaced azimuths (0..360°) at `--elevations` (comma-separated, default `20`) |
| `--views all_angles` / `full360` | 8 azimuths × elevations 0/20/45° + top + bottom (26 angles) |
| `--views orbit8`, `orbit12`, ... | shorthand full-circle angle sets |
| `--camera-mode follow` *(default)* | constant scale, camera follows the character's centre each frame; framing is fitted in **screen space** so depth (a long stride) cannot shrink the subject |
| `--follow-percentile P` | follow mode: percentile of the per-frame projected body extent used for the constant framing (default 72; 100 = old worst-case framing) |
| `--camera-mode global` | one fixed union-bbox camera showing the whole trajectory |
| `--camera-mode per-frame` | tight re-framing on every frame (legacy behaviour) |
| `--clip auto` *(default)* | uses the active Action, or the last Action in the file |
| source `.blend` / `.glb` / `.gltf` / `.fbx` | any of these can be audited directly |
| `--stride N` | alias for `--step` |

Outputs in `--output`:

- `f<frame>_<angle>.png` — one full-resolution render per frame × angle
- `sheets/frame_<frame>.jpg` — all angles for a single frame
- `contact_sheet.jpg` — summary grid over up to `--max-sheet-frames` (default 24) frames
- `animation_report.json` — complete image manifest, camera parameters, frame timings,
  bounding boxes, optional ground clearance and strain
- `frames_manifest.csv` — flat CSV of `frame, time_sec, view, azimuth, elevation, image, camera`

Legacy invocations from above (`--clip ... --frames ... --views ... --output ...`)
remain backwards compatible; the only default change is `--camera-mode follow`
instead of per-frame tight re-framing (pass `--camera-mode per-frame` to restore it).
