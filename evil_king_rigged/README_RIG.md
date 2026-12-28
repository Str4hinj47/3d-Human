# Evil King — Game-Ready Rigged Character

**Source model:** `Meshy_AI_Armored_King_20261228_image-to-3d-texture.zip` (Google Drive, 2026-12-28 17:34 UTC — the latest Meshy king in Drive)
**Pipeline:** FBX import → grounded at Z=0 → hand-placed 21-bone humanoid skeleton fitted to the mesh → custom skinning (distance-to-bone weights + anatomical zone rules for crown/beard, pauldrons, fauld skirt + mesh-graph smoothing, max 4 influences/vertex) → posed & visually verified in Blender with the `blender-vision` tool (stride / arms-raised / crouch renders, see `pose_proof_*.png`).

## Files

| File | What it is |
|---|---|
| `EvilKing_Game.glb` | **Game build (GLB):** 69,888 tris, 21 joints, skinning, 3 embedded 2048² PBR textures (base color, normal, metallic-roughness). 13 MB. Use for Unity/Godot/web/Blender. |
| `EvilKing_Game.fbx` | **Game build (FBX):** same mesh/rig, textures embedded, axis preset Forward=-Y / Up=Z baked. Use for **Unreal Engine**. |
| `EvilKing_Game.blend` | Game build in Blender (decimated mesh + armature + weights) — animate/tweak here. |
| `EvilKing_Rigged_Master.blend` | **Master:** original 194,134-tri Meshy mesh, same rig/weights, packed textures. For cinematics/high-quality renders or re-decimation. 32 MB. |
| `hero_render.png`, `pose_proof_*.png` | Visual QA renders (rest hero shot + stride / arms-raised / crouch deformation proofs). |
| `scripts/` | `build_rig.py` (full rig builder), `pose_test.py` (deformation test poses), `blender_shim.py` + `build_stubs2.py` (how Blender was run headless in the sandbox via the PyPI `bpy` wheel). |

Both game exports were re-imported and verified: correct bounds (1.223 × 0.401 × 1.898 m, feet at Z=0), 21 bones, all skin weights present, ≤4 influences per vertex.

## Skeleton (21 deform bones)

Rest pose = the Meshy's A-pose-ish stance (arms hanging ~50° below horizontal), feet grounded, origin at ground centre between the feet. In Blender the character faces **−Y**, character-left is **+X**.

```
pelvis
├─ spine ─ chest ─ neck ─ head            (crown, hair, beard follow head)
│            ├─ clavicle.L ─ upperarm.L ─ forearm.L ─ hand.L
│            └─ clavicle.R ─ upperarm.R ─ forearm.R ─ hand.R
├─ thigh.L ─ shin.L ─ foot.L ─ toe.L
└─ thigh.R ─ shin.R ─ foot.R ─ toe.R
```

### Blender bone-local axes (all bones, Rotation Mode = XYZ)
Built-in convention used for posing: **Y = along the bone (twist), Z ≈ character-forward hinge plane, X = sideways hinge.**

- `spine / chest` rotation_x + = bend forward · rotation_y = twist
- `head` rotation_x + = nod down · rotation_y + = turn to character's left
- `thigh` rotation_x + = leg swings forward · `shin` rotation_x **−** = knee flex (heel toward butt)
- `upperarm` rotation_x + = arm swings forward · elbow flex = `forearm` rotation_x +
- Arm raise sideways: `upperarm.L` rotation_z **+** / `upperarm.R` rotation_z **−** (mirrored bones)
- `pelvis` rotation_y = hip yaw/roll in walk cycles; lower character with pelvis `location.y` − (local Y is up)

Verified sign conventions are executable in `scripts/pose_test.py` (poses: `stride`, `raise`, `crouch`).

## Engine import notes

- **Unreal (FBX):** Import as Skeletal Mesh. The skeleton root is `pelvis`; bone names are descriptive (not UE-Mannequin names), so for retargeting bind each bone in the IK Retargeter (pelvis→pelvis, spine→spine_01, chest→spine_03, neck→neck_01, head→head, clavicle.*→clavicle_*, upperarm.*→upper_arm_*, forearm.*→lower_arm_*, hand.*→hand, thigh.*→thigh_*, shin.*→calf_*, foot.*→foot, toe.*→ball_*). Set the retargeter's source pose to this character's A-pose first (Mannequin T-pose ≠ this rest pose), or animate in Blender and export per-animation FBX with `bake_anim=True`.
- **Unity / Godot (GLB):** Import as Generic rig (not Humanoid — names aren't Mixamo-standard) and map bones manually, or rename in Blender on a copy. GLB is Y-up; Blender import converts back automatically.
- **Blender animation:** open `EvilKing_Game.blend`, Pose Mode on `EvilKing_Armature`. No IK/driver setup — clean FK only, intentionally game-export friendly.

## Known limitations (by design)

- **Hands are rigid gauntlets.** Meshy fused the fingers into the gauntlet geometry, so there are no finger bones — adding them would tear the fused mesh. Hand = one bone per side. (If finger animation is ever required, the hand geometry needs finger separation first.)
- **No facial/jaw bones.** Face, beard and hair are fused geometry weighted to `head` (beard tip blends slightly into neck/chest so it rests on the chest). The crown follows `head`.
- **Pauldrons & fauld skirt are rigid armor plates** weighted to the nearest bones (pauldron: upperarm + clavicle blend; fauld front plates: pelvis/thigh blend). They deform cleanly in the tested range (full stride, arms raised ~98°, deep crouch) — extreme overhead raises >~120° may clip slightly; pull the pauldron root verts toward `clavicle` in Weight Paint if your animations go there.
- 69.9k tris (game) / 194k tris (master), 2048² textures — hero-character budget, not crowd budget. Re-decimate from the master if you need a cheaper LOD.

## Rebuilding

`scripts/build_rig.py` is fully deterministic (joint positions were measured from the mesh: shoulder/elbow/wrist, hip/knee/ankle, neck/head landmarks). In a normal Blender install:

```bash
blender --background --factory-startup --python build_rig.py -- master   # high-poly master .blend
blender --background --python build_rig.py -- game                       # decimated + .blend/.glb/.fbx
```

(The sandbox used a PyPI `bpy` 4.2 wheel + stub X11/GL libs because apt/Blender downloads were blocked there — see `scripts/blender_shim.py` / `build_stubs2.py`. Not needed on a machine with real Blender.)

— Rigged & QA'd with `blender-vision` (multi-angle Cycles renders + geometry diagnostics on every step).

## FaceHD update (2026-12-28) — boosted face resolution

New files (everything else unchanged — same 21-bone rig, same skin weights):

- `EvilKing_Game_FaceHD.glb` / `.fbx` / `.blend` — game mesh with dedicated face textures
- `EvilKing_Master_FaceHD.blend` — master mesh with dedicated face textures
- `face_textures_game/`, `face_textures_master/` — the standalone 2048x2048 face maps
  (base, normal, roughness, metallic) if you want to wire them up by hand in your engine
- `face_before.png`, `face_after.png`, `face_after_turn.png` — same-camera close-up proofs

What changed:

- The face UV islands were repacked into their own dedicated 2048x2048 tile at ~5.0x
  linear scale (~25x the texels they had in the original shared atlas, where the whole
  face had only ~50k texels). All four PBR maps were resampled into the tile with edge
  dilation; normals renormalized.
- Base color detail-enhanced with an FSRCNN x4 super-resolution model (detail layer
  added over the sampled color, so colors stay faithful to the source).
- Game mesh only: face faces subdivided once (38,706 verts total, +3,830) for denser
  geometry; skin weights interpolated automatically, max 4 influences re-enforced.
- The mesh now has 2 material slots: `Material.001` (body, original atlas) and
  `EvilKing_FaceHD` (face). In the GLB, roughness+metallic are packed into a single
  metallicRoughness texture per material (standard glTF); the FBX embeds all 8 maps.
- Verified: blends reopen with textures packed, GLB/FBX re-import cleanly (21 bones,
  both materials), head-turn pose deforms without seams.
- Rebuild: `scripts/build_facehd.py` (needs OpenCV's dnn_superres FSRCNN model;
  falls back to unsharp masking if unavailable). Close-up renderer: `scripts/render_face.py`.
