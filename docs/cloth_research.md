# Cloth simulation for the fighter's shorts — research & decision

**Requirement:** the fighter model must wear shorts that behave like cloth (researched
heavily per request), while the whole character ships as a single glTF/GLB that plays
inside the three.js cage-fighter game and stays inspectable clip-by-clip.

## 1. Why this is a non-trivial problem

Blender's cloth simulation is a **physics cache** (vertex positions over time). The
glTF 2.0 format that the game consumes has no concept of physics caches — it carries
geometry, joints/skinning, and **morph targets**. An export without conversion ships a
frozen drape (the "cape of cardboard" problem). Any workflow must therefore convert the
simulated motion into one of the portable forms below (sources: Codrops cloth→three.js
tutorial; Rigsmith HeroBake devlog; game-cloth survey).

## 2. Candidate techniques ( researched )

| Technique | Runtime cost | Exactness | glTF support | Verdict |
|---|---|---|---|---|
| **Runtime cloth in the browser** (verlet/PBD on a proxy grid pinned to the waist, colliding with thigh capsules) | High (per-frame solver in JS) | Reactive but approximate; collisions vs skinned body must be re-implemented | Custom engine code, not asset data | Rejected for the asset: duplicates the physics, hard to make deterministic/inspectable; industry keeps runtime sim only for reactive hero items |
| **Baked bone chains** (3–6 sim-driven bones per garment, constraints baked to keyframes) | Very low | Approximate — measured studies (HeroBake devlog, cape test) show 20–23 mm average error, 5–8 cm at hems in fast moves; "For a skirt close to the legs you will see it" | Native | Rejected: a kick lifts the thigh 100°+; hem error would clip visibly |
| **Baked morph targets / shape keys** (one shape key per simulated frame, keyed 0→1 per frame — the MDD point-cache→shape-keys→glTF route) | Low–medium | **Exact** — every frame stores the true simulated positions | Native (glTF weights channels; three.js `morphTargetInfluences`) | **Chosen** — short clips, small garment; memory is the only cost |
| Alembic / vertex cache | Very low | Exact | Not in glTF (engine-specific) | Rejected |
| Data-vertex-texture (VAT) | Very low | Exact-ish | Shader work needed in three.js | Rejected |

Cost estimate for our case: shorts ≈ 450 verts × 12 bytes × ~325 total frames across
9 clips ≈ **2–3 MB** of morph deltas — negligible next to the 840 k-vertex hair mesh.

## 3. Blender-side simulation setup (from the Blender manual + pro tutorials)

Rules that the sources agree on, all applied here:

1. **Modifier order is the #1 failure cause.** The stack must be
   `Armature → Cloth` on the garment: the skeleton deforms first, the cloth then
   simulates the *deformed* garment (Blender manual "Examples"; VRCreators cloth
   tutorial; game-cloth survey). Same rule for the collider: `Armature → Collision`.
2. **Pinning via a weighted vertex group** (`Cloth → Shape → Pin Group`).
   The weight *is* the pin strength: 1.0 = rigid anchor, gradients prevent the
   "floating above the body" artifact. Waistband = 1.0, hips = 0.85…0.35,
   legs/hem = 0 (free). In the Blender 5.x Python API this group is
   `cloth.settings.vertex_group_mass` (RNA UI label: "Pin Vertex Group", verified in
   `rna_cloth.cc`), with `pin_stiffness` as the spring stiffness.
3. **Never collide against the full body mesh.** Use a decimated duplicate as the
   collider (game-cloth survey: "never collide against your full character mesh";
   VRCreators: simplified duplicate, ~0.015 m collision distance). We decimate the
   52 k-vertex body to ~4 % for the collider.
4. **Quality steps 10–12 is enough for game cloth**; self-collision stays OFF unless
   the garment visibly folds through itself (it is "the single most expensive toggle").
   Fabric preset: **Cotton** (tension/compression 15, shear 15, bending 0.5,
   damping 5) with air damping 1.0 — "Cotton for general clothing" per the survey.
5. **Dynamic Mesh ON** (Blender manual: rest shape recalculated every frame from the
   modifiers above Cloth) so the sim's rest follows the skinned garment instead of the
   bind pose.
6. **Simulate sequentially from before the first frame.** Cloth depends on every
   preceding frame; fast teleports break the solve (Blender manual "Examples"). We run
   8 settle frames in the clip's first pose (negative cache frames, action holds the
   first key via constant extrapolation) before recording.
7. Simulation topology stays small; smoothing is added visually (shade smooth), never
   as sub-div above Cloth for the export copy.

## 4. Getting the baked sim through glTF *with skinning*

glTF applies morph target deltas **before skinning** (Khronos glTF 2.0 spec; confirmed
in engine write-ups). Our raw delta is measured *after* skinning
(`sim − armature-only`), so each vertex delta is un-skinned first:

```
S_b = pose_matrix(bone) · rest_matrix(bone)⁻¹        (armature space)
R_v = Σ_b w(v,b) · S_b[3×3]                          (v's blended skin matrix)
Δ_pre(v) = R_v⁻¹ · (sim(v) − skin_only(v))
```

Shape key k for frame *i* stores `basis + Δ_pre(i)` and is keyed
`0 → 1 → 0` at `i−½, i, i+½`, giving the exact simulated pose at every baked frame and
a smooth crossfade between frames. The per-clip keyframes live in a shape-key action on
the mesh, pushed onto an NLA track **named identically to the armature clip**. The
glTF exporter merges same-named NLA tracks across objects into one animation
(verified in `io_scene_gltf2/blender/exp/animation/tracks.py` + `anim_utils.py`:
`tracks[track_name].append(...)` is global across objects), so each clip carries both
its bone channels and its shorts-morph channels in a single glTF animation. three.js
`AnimationMixer` drives both automatically.

## 5. Sources

- Blender Manual – Cloth Examples (pinning to armature, sequential sim):
  https://docs.blender.org/manual/en/latest/physics/cloth/examples.html
- Blender Manual – Cloth Settings / Shape (Pin Group, Dynamic Mesh, Rest Shape Key):
  https://docs.blender.org/manual/en/latest/physics/cloth/settings/shape.html
- Blender 5.0 RNA source `rna_cloth.cc` (pin group = `vertex_group_mass`):
  https://github.com/blender/blender/blob/blender-v5.0-release/source/blender/makesrna/intern/rna_cloth.cc
- Codrops – Exporting a Cloth Simulation from Blender to an Interactive Three.js
  Scene (MDD → shape keys → glTF morph animation):
  https://tympanus.net/codrops/2025/08/20/exporting-a-cloth-simulation-from-blender-to-an-interactive-three-js-scene/
- Game-cloth survey (shape keys vs bone chains vs runtime; collider decimation;
  quality guidance): https://bitsoulhosting.com/marketplace/blog/cloth-simulation-game-characters-blender-unity-unreal-godot
- Rigsmith HeroBake devlog (measured bone-bake approximation error, why morphs win):
  https://rigsmith.itch.io/herobake/devlog/1919169
- VRCreators – Blender cloth for avatar clothing (decimated collider, pin gradients,
  modifier order table): https://vrcreators.net/docs/vrchat/blender-clothing-cloth-simulation-mega-tutorial
- Khronos glTF 2.0 morph-before-skinning rule (practical summary):
  https://www.npcmotion.com/glossary/blend-shapes

## bpy 5.0.1 headless findings (from building the fighter, Dec 2025)

Verified by controlled bisect probes (`/tmp` probes of the 2-CPU sandbox) and the
full 9-clip bake. These override/extend the research above for headless bpy:

1. **Never touch `point_cache`.** Assigning `point_cache.frame_start` or
   `frame_end` (any value) freezes the cloth sim entirely — output becomes
   constant for every subsequent frame. `ptcache.bake_all` / `free_bake_all`
   report success but do not make the sim run. With the DEFAULT cache
   (frames 1..250) the sim runs correctly under strict sequential
   `scene.frame_set()`. The settle pre-roll therefore must live at frames
   1..8 (clip actions are shifted +8; the active action's constant
   extrapolation holds the first pose during pre-roll).
2. **Shape keys freeze a running sim.** Creating shape keys (or keyframing
   them) while a cloth modifier is simulating freezes it; a mesh that already
   has keys also freezes a *restarted* sim on file reload. Structure: run
   every clip's sim on the key-less mesh, record vertex arrays in memory,
   then create all shape keys + fcurves after the last frame_set.
3. **Morph NLA strips must be configured after key insertion.** A strip
   created on an empty action derives a wrong action-frame mapping (off by
   the settle count) and, worse, `strip.action_slot` stays None — the NLA
   evaluates nothing and the glTF exports constant-zero weights. Fix:
   after keying, set `frame_start/action_frame_start/action_frame_end/
   frame_end` explicitly and bind `strip.action_slot = action.slots[0]`
   (slot id `KEKey`).
4. **Blender 5 layered actions:** `action.fcurves` is gone; fcurves live in
   `action.layers[*].strips[*].channelbags[*].fcurves`. `kb.keyframe_insert`
   snapshots the key block's *current* value — set `kb.value` before each
   insert to build the 0→1→0 weight triangle.
5. **Collider friction 5 (default) grips fabric.** During kick chambers the
   sweeping thigh drags the hem up to the waist where it jams. `friction 0.1`
   lets the leg slide through the sleeve; with `distance_min 0.02` the
   garment stays off the skin. Pin gradients: pelvis
   `[1, .85, .65, .45, .30]`, shared hip ring `0.30`, legs
   `[.25, .12, .05, .02]`.
6. **Fit slabs must exclude the A-pose arms** (`max_abs_x≈0.24`). Arm verts
   inflate a sleeve ring's q98 radius to ~0.30 m (thigh is ~0.09), and
   `use_dynamic_mesh` then preserves that inflated rest shape — a permanent
   trumpet flare.
7. **No closed crotch panel.** A fan closing the pelvis tube blocks the
   thigh collider during knee chambers (fabric shoved 0.3–0.5 m up the leg).
   Real leg openings: pelvis tube → hip ring; both leg sleeves hang from
   *shared* ring columns (16..32 and 0..16, wrapping), so the garment is one
   closed island with open leg holes.
8. **glTF timing:** clips exported at frames 9..N+8 produce animation inputs
   starting at 0.3 s; three.js holds the first pose for that prefix and
   combat_data hit timings desync. Post-process the GLB: subtract each
   animation's minimum input time (skip Walk).
9. **QA numbers (final bake):** garment→body distance median ≈ 6 cm,
   max ≈ 0.14–0.20 m at kick extremes (loose-hem lag, physically plausible);
   morph weights sum to exactly 1.0 per sampled frame; one target active per
   frame; 476 targets; 0 NaN; durations synced to viewer/combat_data.json.

## Wrap/retarget post-mortem (bake #5, Dec 31)

The "scarecrow arms + fat tubes" screenshots traced to two independent bugs:

1. **Retarget aim pairs were offset by one joint.** CMU names joints after the
   bone they *start*: `LeftArm` is the shoulder joint, `LeftForeArm` the elbow,
   `LeftHand` the wrist. Aiming `upper_arm` along `LeftShoulder->LeftArm` (the
   clavicle, which points out-and-up) raised the whole arm; forearms then hung
   vertically with no elbow bend. Correct pairs: upper_arm `LeftArm->LeftForeArm`,
   forearm `LeftForeArm->LeftHand`, hand `LeftHand->LeftFingerBase`.
2. **`ring_points` takes METERS along the axis, not a bone-length fraction.**
   The wrap builder passed fractions (0.42..1.0), placing rings 0.4–1.0 m past
   the elbow — long tubes floating off the arm, rigid-skinned so they followed
   the (broken) forearm rigidly. Ring radii must come from ring-local limb
   fits (`fit_ring_radius`: q95 perpendicular distance over verts within 9 cm
   of the ring center → r≈0.05–0.06 on this rig).

QA renders live in `renders/bv_fighter_check/` (`v5_guard`, `v5_punch`).
Render-tool note: when auditing the GLB in Blender, mute the shape-key NLA
tracks of EVERY mesh and zero key values, or all nine clips' morphs play
simultaneously (a skirt artifact three.js never shows).
