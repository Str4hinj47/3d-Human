# Neymar stepovers → 3D rigged human (motion capture & retargeting)

**Revision 9 — no more estimation: kit, boots, proportions, keyed motion.** The capture route is
kept below for the record, but the deliverable no longer runs through it. Two new scripts:

*`work/build_kit.py` -- the kit is cut out of the body surface.* Each garment is a copy of the body
faces in a region, pushed off the skin along its own normals, solidified, and it inherits the body's
vertex groups, so it deforms with every joint instead of intersecting the shoulder or knee.
Jersey: height band 0.935-1.385 m, short sleeves cut square to the upper arm at 11.5 cm, collar by a
neck-radius exclusion. Shorts to mid-thigh, socks to the knee with a white cuff, boots below the
ankle. Hems and cuffs are trimmed with real bisect planes, because a weight-based boundary is a
zig-zag of triangles that reads as a scalloped edge however much you smooth it. Build is also
corrected to 1.75 m and 6% slimmer in X/Y: the asset is a generic 1.705 m male and Neymar is a lean
1.75.

*`work/key_neymar.py` -- the move is keyed, not fitted.* Six touches at 15 frames each (2 per second,
his cadence), each swing foot starting outside the ball, lifting its knee over it (86 deg thigh,
104 deg knee) and landing inside, thigh abduction 18 -> -8 deg, pelvis yaw 11 deg with the feet and
the chest counter-rotating 9, neck flexed so his eyes are on the ball, arms hanging with 20 deg
elbows so the hands stay at the hips. Knee flexion peaks at 131 deg. Two rig-specific traps that had
bitten every previous round are handled explicitly in the code with comments: positive `neck.flexn`
tips the head *back* on this rig, and elbow flexion *lifts the hand* to chest height, so a "bent"
elbow has to be a small one.

The feet are planted by measurement, not by eye: after keying, the pose goes through the rig's FK,
the lowest sole is found per frame, and the root is dropped by exactly that, so the bob comes from
the knees. (Doing it the other way -- a sine on the root -- floats him above the pitch, because the
rig has no IK.)

Deliverables: `neymar_keyed_broadcast.mp4`, `neymar_keyed_front.mp4`, `neymar_keyed_views.mp4`
(side by side), `neymar_keyed_sheet.jpg`, `neymar_keyed_kit.blend` (rigged, dressed, 90-frame action).

*Known defects:* the jersey's shoulder and sleeve boundaries still show ragged edges where the shell
crosses the bone-weight boundaries, and the collar reads a little low from behind; the face is the
generic asset's. Both are geometry-polish work, not motion work.

**Revision 8 — it was never Neymar.** The rig was being fitted to a body that changed person
mid-shot. `mp.solutions.pose` is a *one-person* detector: on every frame it returns whichever person
its detector scores highest. In this clip Neymar is surrounded by a red-shirted defender, Davies
(#19) in the foreground and a goalkeeper, and on frames ~60 and ~80 the landmarks are drawn on the
**red defender** -- verified by overlaying the skeleton on the pixels (`tracker_compare2.jpg`). A
second, independent symptom: the tracked shoulder width collapses to 18 px while the body height
stays above 320 px (frames 198-204), i.e. a skeleton folded onto the wrong subject. That is why the
limbs appeared to teleport and why nothing matched his motion; no amount of smoothing can repair it.

*The replacement tracker.* `work/track_subject.py` adds the two things the one-stage pass had
missing:

1. **identity persistence** -- the torso patch from a reference frame is matched forward with
   normalised cross-correlation over a small search window and four scales, with camera motion
   removed by phase correlation (this clip pans hard) and a velocity prediction. The torso is used
   because it does not deform the way arms and legs do.
2. **an identity test** -- the fraction of navy (PSG) versus red (Bayern) pixels inside the matched
   patch. A match that lands on a red torso is rejected, and rejected frames are marked rather than
   trusted: 220 of 304 frames lock onto Neymar, and all 220 inside the stepover window (0-146).
3. **top-down landmarks** -- the pose network runs on a 512x512 crop of that box instead of the full
   1080p frame, so the body is roughly three times larger in its 256x256 input. This is the standard
   top-down layout (HRNet/RTMPose/AlphaPose/MMPose all do it) and it is the only part of the
   professional pipeline that is reachable here (see the note below).

With those landmarks the fit is a different animation: the ball stays with his real dribble and the
feet step over it, instead of sliding across the grass (`neymar_subject_vs_source.mp4`, source left,
render right). Arm abduction was also capped from 105 to 62 deg, because from behind the elbows are
regularly occluded and the solver was splaying both arms straight out sideways to satisfy them.

*Why not a "proper" 3D tracker.* Every single-view 3D human system worth using -- GVHMR, WHAM, TRAM,
4D-Human, MotionBERT, RTMW/MMPose -- needs both a GPU and weights hosted on huggingface, openmmlab or
Google Drive; this sandbox has 2 CPU cores, 3 GB of RAM, no CUDA, and outbound access to pypi, github
and codeload only. `download.openmmlab.com` and `huggingface.co` both fail to connect, and GitHub
release assets redirect to `objects.githubusercontent.com`, which is also blocked -- verified, not
assumed. MediaPipe's bundled BlazePose is the only pose network that can actually be run here, so the
work went into the parts around it that were wrong: identity, resolution, and the fit.

*What is still imperfect.* The 2D reprojection residual stays at ~30 px median / 80 px p90, so this is
a faithful skeleton, not a rotoscope: when the arms are occluded (frames ~46-52) they still spread too
wide, and the last few frames of the window collapse when the defender crosses in front. Trimming the
window to 70 frames removes the tail.

**Revision 7 — the twitching, and a second version to choose between.** The rendered motion was
still wrong in a way no still frame shows: the solved root jumped by up to 25 cm *between frames*
(180 m/s^2 of acceleration) and the joint angles carried ~9 deg of second difference. At 30 fps that
is a twitching, teleporting body. Two causes, both mine:

* the fit itself is only as smooth as the landmarks it chases, and MediaPipe's broadcast track is
  noisy at 640 px. `smooth_motion.py` now Savitzky-Golay filters the root over ~0.4 s and the joint
  angles over ~0.17 s and then caps the frame-to-frame step, which takes the root's acceleration
  from p95 63 / max 182 to **max 1-2 m/s^2** and the joints' second difference from p95 8.8 deg
  (max 30) to **p95 3.2 (max 7.5)**;
* my foot-lock pass was allowed to shift the root by up to 45 cm inside a contact interval, which
  made the jerking *worse* (338 m/s^2). It is now rate limited to 10 cm and applied before the
  smoothing, so it can only nudge.

Two side views were also wrong for a simple reason: the ball sat 45 cm *beyond* his plane, and since
he faces away from the lens that means behind him. It now sits 18 cm on the camera side, exactly on
the pixels it was tracked at (orthographic depth does not change its projection) and never hidden.

**A second, clean version.** A single low-resolution broadcast view cannot resolve limb depth, so the
fit keeps landing on configurations a footballer never adopts. `procedural_stepovers.py` animates the
move instead of estimating it: a repeatable 1.07 s two-step cycle over a stationary ball, weight
shifting side to side, each swing leg lifting its knee over the ball and planting with a soft knee,
the planted foot never moving, arms counter-swinging with the hands at the hips. Every angle is a
hand-chosen number inside a human range, so it can never contort — it simply is not his exact timing.

Both are in the preview and on Drive (`neymar_stepovers_*` is the fit, `neymar_stepovers_procedural`
and `neymar_stepovers_vs_procedural` are the clean version and the side-by-side).

**Revision 6 — a pitch, the ball, and steps that land.** Three things were missing from the
deliverable: any ground, the ball he is actually stepping over, and the feeling that his feet push
him along.

* **Pitch.** `bake_pose.py` now builds the scene: a 150 x 150 m plane with a mown-stripe shader and
  white markings (touchline, goal lines, 18-yard line) so scale and contact can be read against
  something. The rig is re-grounded against the deformed mesh *before* the pitch is added, so the
  plane can never influence the grounding.
* **Ball.** `track_ball.py` tracks the football itself: white round blobs near his feet, then a
  continuity-constrained choice per frame; the accepted track is converted into the solver's world
  frame with the same stabiliser and the same per-frame pixels-per-metre scale the pose uses, so
  ball and player share one coordinate system. A ball on the ground has a known height (its
  radius), which removes the only ambiguous degree of freedom; its depth is placed just in front of
  his own plane, which an orthographic fit cannot observe anyway. The ball is keyed frame by frame
  and rolls (rotation accumulated from its own displacement).
* **Steps that land.** The solver's contact term can only fight the ankle landmarks so far before
  it starts bending the pose, and MediaPipe's ankles drift forward *with the body* even when the
  foot is down - that is what makes a fitted walk skate. `lock_feet.py` now does the job the way an
  animator does: it finds the footfalls (local minima of each foot's height), takes the planted
  foot's world position as the reference for that contact interval, and shifts the **root** by the
  foot's drift so the foot stays where it landed and the pelvis travels over it, ramping the
  correction out through the swing. Joint angles are untouched, so nothing can deform; only the
  root path changes, by the same few centimetres the ankles were sliding.

**Revision 5 — the foot contact term was dead.** Revision 4 improved the legs, but the figure
still *skated*: the planted foot travelled forward with the body instead of sticking to the pitch.
Three defects, all in the solver's bookkeeping rather than in the pose model:

* **The no-slide term never ran.** Contact weights were computed from the soles' *absolute* height
  with a global threshold, but the root's vertical offset moves with the broadcast camera, so the
  threshold sat below every frame and every weight came out zero. A foot now counts as planted if
  it is within 5 cm of that frame's *other* foot - i.e. the lower foot of the pair carries the
  weight. With the term alive the stance foot stays put and the body travels over it.
* **The root translation had no temporal continuity at all** - it was excluded from the continuity
  block, so it was free to jump every frame to please the ankle landmarks. That is now penalised.
* **The scale is measured, not guessed.** With one pinned scale the fit had to bend the knees (and
  finally stand him on one toe) to explain a leg that looked short because he had run away from the
  lens; with a free scale it simply crouched. It is now measured every frame from the image - the
  hip-to-ankle pixel distance of the more extended leg, which during stance is a near-straight
  0.75 m - smoothed and used as an anchor (median 350 px/m over the clip, 330-430 band).
* MediaPipe's ankle and wrist landmarks jitter by 10-20 px frame to frame even on a planted foot, so
  the 2D targets are smoothed with a 5-frame Savitzky-Golay before the solve instead of being
  followed to the pixel.
* Two priors stop the remaining single-camera degeneracies: the elbow is pulled toward a runner's
  ~72 deg carriage (an orthographic camera cannot tell a bent elbow from a straight arm aimed at the
  lens) and the ankle toward flat (one foot had been pegged at the "toes down" limit for the whole
  clip).

**Revision 4 — the running legs.** Revision 3 fixed the mirrored fit, but the parts where he
runs still read badly: the right leg looked stiff and splayed, and from any side view the body was
sitting back on its heels with both legs stretched out in front of it (invisible from the broadcast
angle, obvious from everywhere else). Four separate causes, all of them leg-specific:

* **the pixels-per-metre scale was pinned to one value**, but the player runs towards and away from
  the lens, so his apparent height changes by ~20% over the clip. With one scale the only way to
  explain a short leg in the image is to bend the knee, so both knees were permanently bent
  (median 41°) *and* the pelvis had to drop to stay consistent. The scale is now one free, smoothly
  varying number per frame (339–405 px/m over the clip);
* **GHUM's thigh/shin *directions* were being trusted at full weight.** Their fore/aft component is
  genuinely useful (the 2D fit is blind to depth) but their *lateral* component flip-flops by ±0.6
  from frame to frame on a distant back view — and at that weight the noise beat the image: the
  solver satisfied it by twisting the thigh to its limit, which swung the whole lower leg out
  sideways. The right foot ended up 0.6 m off the midline. Legs now get less than half the weight of
  the trunk and arms, the thigh's axial twist (invisible to one camera, only spins the knee) is
  bounded to ±25° and priors toward zero;
* **nothing kept the feet in the body's plane.** The root carries no depth translation, so sliding
  both feet forward while lowering the pelvis costs almost nothing in reprojection — that was the
  "sitting" pose. Each foot now pays a penalty for depth outside a 0.25 m band;
* the tucked-leg stance survived because the knee-angle targets are the only signal that says
  "bent knee" rather than "leg pointing at the camera", and they were being overridden.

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
| deformed-mesh lowest vertex per frame | **−0.009 … +0.007 m** |
| pelvis height above the pitch | 0.69 – 0.88 m |
| knee flexion | 0° … 95° (median 38°) |
| foot plant | 5 left / 8 right footfalls, each held by a root correction of up to 45 cm |
| ball | tracked from the pixels, keyed on all 116 frames, radius 0.11 m on the ground |
| pixels-per-metre scale | measured per frame from the image (median 350) |
| 2D reprojection error of the fitted skeleton | median 30 px, p90 82 px on a 1080p frame |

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
python work/solve_pose.py   --block 26 --dir-w 8 --dir-sign -1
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
directions (for the trunk and arms) and on the foot-contact, knee-angle and foot-depth terms (for the
legs). What is left is honest monocular ambiguity rather than a broken rig: the arms (wrist
landmarks are the noisiest part of the track) are the least certain, the ball is only
tracked while it stays near his feet, so during the final shot into the goal it stays where it was
last seen rather than flying, and the ball-side shuffles still allow a centimetre or two of slide
per frame because MediaPipe's ankles move by that much between frames, the head tips back a little on
the frames where his face is fully hidden, and fine depth details (how far a knee drives past the
body) are approximate. For production-grade world-grounded motion, replace steps 1–3 with
GVHMR (SMPL-X in a world frame) and keep `bake_pose.py`:

```bash
pip install "gvhmr[preproc]" && gvhmr auth smpl   # MPI SMPL/SMPL-X registration
gvhmr demo -i neymar.mp4                          # → hmr4d_results.pt (SMPL-X params)
```
