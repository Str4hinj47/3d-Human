# Neymar stepovers → 3D rigged human (motion capture & retargeting)

**Revision 3 — the mirrored fit.** Two earlier revisions of this job produced a body that
looked *crooked*: crouched, twisted, arms crossing, legs splayed. The rig and the bake were both
fine. The bug was in the fit's screen mapping: image-right was mapped to −X, so every solve was
the **mirror image** of the real motion. A mirror fits a single view almost perfectly (under an
orthographic camera depth is invisible), which is why the 2D residual looked good while the
rendered 3D was nonsense — the body had to cross itself to satisfy the landmarks, and no amount of
prior tuning could fix that. With the mapping corrected (+X to image-right, rig yawed 180° because
the shot is from behind) and with MediaPipe's GHUM *directions* used as depth evidence, the same
player now reads as a runner from every angle.

## 1. Best open-source video → 3D skeleton movement tracking

| Method | License / access | Output | Best for |
|---|---|---|---|
| **GVHMR** (SIGGRAPH Asia 2024 / TPAMI 2026, [zju3dv/GVHMR](https://github.com/zju3dv/GVHMR), modern fork [ryanrudes/gvhmr](https://github.com/ryanrudes/gvhmr)) | Non-commercial research; checkpoints on Hugging Face, **SMPL/SMPL-X body models registration-gated by MPI** | World-grounded SMPL/SMPL-X params + 24 3D joints per frame, handles a moving camera | **State of the art** for in-the-wild monocular video → global 3D motion |
| **WHAM** (CVPR 2024, [yohanshin/WHAM](https://github.com/yohanshin/WHAM)) | MIT code; SMPL registration + research checkpoints | World-grounded SMPL + 3D joints, contact-aware trajectory | Global trajectory with foot contacts |
| **4D-Humans / HMR 2.0** (ICCV 2023, [shubham-goel/4D-Humans](https://github.com/shubham-goel/4D-Humans)) | Research; Hugging Face checkpoints | Camera-frame SMPL mesh + 3D joints, multi-person tracking | Multi-person video |
| **MediaPipe BlazePose GHUM 3D** ([google-ai-edge/mediapipe](https://github.com/google-ai-edge/mediapipe), Apache-2.0) | **Fully open, weights bundled in the pip wheel, offline CPU** | 33 2D + 33 metric 3D "world" landmarks per frame | Zero-dependency CPU execution, no gated models |

GVHMR is the strongest open-source method for this exact task, but it needs CUDA, Hugging Face
checkpoint downloads and MPI-registered SMPL/SMPL-X body models — none available in this
CPU-only sandbox with restricted egress. The tracker is therefore **MediaPipe BlazePose GHUM 3D**
(Apache-2.0, bundled weights, offline), and — this is the key change in revision 2 — only its
**2D landmarks** are trusted. Its depth output is not used at all.

## 2. Pipeline (revision 3)

1. `work/extract_pose.py` — MediaPipe Pose (complexity 1, full GHUM-3D model) on all 304 frames;
   303/304 detected, locked onto Neymar (#10). Output `pose_raw.json` + `pose_overlay.jpg`.
2. `work/stabilize_video.py` — tracks the broadcast pan/tilt/zoom from background features
   (sparse LK flow → per-frame similarity → accumulated camera path, `camera_path.json`).
3. `work/solve_pose.py` — constrained 2D→3D fit of the rig (`work/rig_fk.py` holds the FK):
   - 45 parameters per frame (pelvis translation + 43 joint angles) solved with
     `scipy.optimize.least_squares`, blocks of 26 frames with temporal continuity;
   - **bone lengths are hard-wired to the rig** — every bone is placed by rotating its rest
     offset from its parent's head, so stretching/squashing is impossible
     (validated: `max_stretch = 0.00000 m`);
   - **anatomical joint limits** as hard bounds + soft walls;
   - **rig turned 180° before solving** (`--yaw 180`): the clip is shot from *behind* the player,
     and the rig's left/right naming is laid out for a camera in front of it;
   - **consistent screen mapping** — image-right is +X for a camera in the broadcast direction.
     (The first two revisions had this sign flipped, so every fit was the *mirror* of the real
     motion: it read as a good 2D fit while the body crossed itself, which is what made the
     character look crooked no matter how the priors were tuned.)
   - **GHUM 3D direction targets**: MediaPipe's world landmarks pin the *direction* of the trunk,
     thighs, shins, upper arms and forearms per frame (positions are ignored, so GHUM's metric
     error cannot deform the body). This, plus per-frame knee/elbow angles from the same source,
     is what resolves the depth ambiguity that a single camera leaves open;
   - **pelvis/spine pitch and roll pinned** to a natural athletic posture: under an orthographic
     camera torso pitch is invisible, and left free the optimizer folds the spine into a diver
     or arches it into a backbend, both of which fit the image equally well;
   - **per-frame scale free** (smoothness + weak anchor, 385–458 px/m): the player runs toward and
     away from the lens, and a single scale forces a fake crouch when he is further away;
   - **2D reprojection objective**, **foot-contact (no-slide) term**, temporal continuity, and
     mild sagittal/arm-carriage priors.
4. `work/bake_pose.py` — bakes the solved angles onto the 55-bone rig in Blender, keys every bone
   parent-before-child, yaws the rig 180° so the "front" camera looks at his back exactly like the
   broadcast, then **re-grounds every frame against the deformed mesh** (±2 cm of Z=0). Exports
   `.blend` + `.glb`.
5. `work/animation_vision.py` — the upgraded Blender Vision tool (§3) audits all frames × angles.
6. `work/make_previews.py`, `work/make_sheets.py` — comparison MP4/sheets, broadcast MP4.

Sanity metrics of the delivered solve:

| Check | Value |
|---|---|
| bone stretch (max, all bones, all frames) | **0.00000 m** |
| deformed-mesh lowest vertex per frame | **−0.016 … +0.022 m** (never floats, never sinks) |
| pelvis height above the pitch | 0.66 – 0.89 m |
| lowest sole height per frame | 0.00 – 0.04 m |
| knee flexion | 2° … 85° (median 41°) |
| 2D reprojection error of the fitted skeleton | median 28 px, p90 71 px on a 1080p frame (player ≈ 628 px tall) |
| joint-angle jitter (2nd difference, 95th pct) | 6° at 30 fps |

The reprojection error is deliberately allowed to be a few percent of body height: the depth
evidence (GHUM directions, joint limits, contacts) is what makes the *motion* read correctly, and
chasing the landmark pixels to the last few pixels is exactly what produced the earlier contorted
poses.

## 3. Adjustments to the Blender Vision tool

`animation_vision.py` (the original `ANIMATION_GUIDE.md` commands still work) now:

- auto-loads `.blend`, `.glb`, `.gltf`, `.fbx` and auto-selects the active/last Action (`--clip auto`);
- generates full 360° coverage with `--orbit N --elevations ...` and `--views all_angles`
  (8 azimuths × 3 elevations + top + bottom = 26 angles);
- `--camera-mode follow` (default) keeps a constant scale while following the character, and now
  frames in **screen space** (`--follow-percentile`, default 72): the body's *projected* extents set
  the frame, so a long stride no longer pushes the camera back and shrinks the character;
- also `global` (one union-bbox camera) and legacy `per-frame` modes;
- fixes the scene frame before every render (the upstream version kept the last evaluated frame);
- writes **every frame × angle PNG**, per-frame all-angle sheets (`sheets/`), a master
  `contact_sheet.jpg`, `animation_report.json` (with ground-clearance metrics) and
  `frames_manifest.csv`;
- unit tests: `work/animation_vision/tests/test_animation_vision.py` (4/4 passing).

```bash
# every frame from 8 azimuths (the full review capture)
python animation_vision.py work/outputs/neymar_stepovers.blend \
  --clip Neymar_Stepovers --frames all --orbit 8 --elevations 15 \
  --scene-fps 30 --ground 0 --size 320 --samples 6 \
  --output work/outputs/neymar_full_360_blend

# 26-angle coverage on key frames
python animation_vision.py work/outputs/neymar_stepovers.blend \
  --clip Neymar_Stepovers --frames 1,24,48,72,96,116 --views all_angles \
  --scene-fps 30 --ground 0 --size 320 --samples 8 \
  --output work/outputs/neymar_all_angles
```

Full reproducible chain:

```bash
python work/extract_pose.py  --video "work/assets/Neymar Step Overs vs Bayern - NoxFut (1080p_ h264_ mute).mp4" --out work/outputs
python work/dump_rig.py     work/assets/human_male_rigged.glb work/outputs/rig_rest.json
python work/stabilize_video.py
python work/solve_pose.py   --block 26 --fix-scale --scale 396 --dir-w 8 --dir-sign -1
python work/bake_pose.py
python work/animation_vision.py work/outputs/neymar_stepovers.blend --clip Neymar_Stepovers \
       --frames all --orbit 8 --elevations 15 --scene-fps 30 --ground 0 --size 320 --samples 6 \
       --output work/outputs/neymar_full_360_blend
python work/make_previews.py && python work/make_sheets.py
```

## 4. Deliverables

| File | Contents |
|---|---|
| `neymar_stepovers.blend` | Blender scene, 30 fps, 116-frame `Neymar_Stepovers` Action on the 55-bone naked rig |
| `neymar_stepovers.glb` | Portable animated GLB (skin + eyes + baked skeleton animation) |
| `neymar_stepovers_comparison.mp4` | Side-by-side original Neymar clip vs. 3D rig retarget (116 frames) |
| `neymar_stepovers_broadcast.mp4` | 640×640 render from the broadcast camera direction |
| `full_360_contact_sheet.jpg` | 8 azimuths × 12 frames review grid |
| `comparison_sheet.jpg` | 8 source-vs-retarget pairs |
| `sample_26_angles_frame48.jpg` | One frame from 26 angles (0/20/45° + top + bottom) |
| `animation_report.json`, `frames_manifest.csv` | Per-frame × angle ground clearance + camera metadata |
| `animation_vision.py`, `ANIMATION_GUIDE.md` | Upgraded Blender Vision animation tool + docs |
| `neymar_full_360_capture.zip` | All 928 renders (116 frames × 8 azimuths) |

## 5. Remaining limits / upgrade path

A single broadcast camera is still ill-posed in depth, so the pose leans on GHUM's estimated 3D
directions. What is left is honest monocular ambiguity rather than a broken rig: the arms (wrist
landmarks are the noisiest part of the track) are the least certain, the head tips back a little on
the frames where his face is fully hidden, and fine depth details (how far a knee drives past the
body) are approximate. For production-grade world-grounded motion, replace steps 1–3 with
GVHMR (SMPL-X in a world frame) and keep `bake_pose.py`:

```bash
pip install "gvhmr[preproc]" && gvhmr auth smpl   # MPI SMPL/SMPL-X registration
gvhmr demo -i neymar.mp4                          # → hmr4d_results.pt (SMPL-X params)
```
