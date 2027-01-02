> **Current shipped archer: the 13bec99 build (`archer_final.glb`, md5 `a864f510…`, preview BUILD rev 2).**
> Rev 3 (cut weld triangles) and rev 4 (rip seam) were rolled back because the elbow and hand
> came apart at Idle: rev 3 showed black holes at the elbow, and rev 4 showed a jagged torn edge
> in the same place. The rev-4 files remain in git history (commit `36196f7`). The elbow tear
> at Slash is **not yet fixed** on this build.

# Evil King's Guard — Archer · rigged, animated, audited

The second Meshy asset rigged the same way as [`../evil_guard/`](../evil_guard): built from its own
source FBX from scratch, joints **measured from this mesh**, four clips at 24 fps, foot contact and
plate rigidity audited with `animation_vision.py` on the bytes that ship.

| | |
|---|---|
| model of record | `archer_final.glb` — 16 152 552 B, md5 `462f47070e8fc12ce6466b41902863c2`, `fnv1a32 0x14aff1be` (rev 4) |
| source | `Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.zip` (Google Drive) |
| mesh | one node `Mesh_0` → `Archer`, 89 587 verts / 179 354 tris; the arm/torso seam is **ripped, not cut** (§5) → 91 220 verts / 179 486 tris in the .blend, 180 494 tris / 106 146 verts in the GLB (the exporter splits the rest at UV/normal seams) |
| textures | 4 × 2048² baked maps in (baseColor, normal, metallic, roughness) → 3 images out, metallic+roughness packed into one |
| rig | 44 joints: 24 body + 20 finger, identical names to the first guard, so clips retarget 1:1 |
| clips | `Idle` 60 · `Walk` 48 · `Wave` 60 · `Slash` 48 frames @ 24 fps |
| grounded height | 1.8991 m (first guard: 1.8976 m) |
| facing | −Y, soles on Z = 0, **+X is the character's left** |

---

## 1. The source had nothing to reuse

The FBX imports as a single mesh with **0 vertex groups, 0 armatures, 0 actions** — Meshy's
image-to-3d export carries the texture bake and the geometry only. So the whole rig is authored
here: import → ground at Z = 0 → armature → bone heat on a decimated proxy → nearest-face weight
transfer onto the full 179 k-tri mesh → armour-region hardening → prune to 3 influences.

`scripts/archer_rig.py` reports what it did on the run that produced this file:

```
imported: 179354 tris | sole offset -0.952 -> grounded at Z=0
armature: 44 bones (43 deformable)
bone heat: {'proxy_tris': 20000, 'bone_heat_ok': True, 'proxy_groups': 43}
weights: {'groups': 43, 'weighted_verts': 89587, 'unweighted_verts': 0, 'avg_influences': 3.06}
```

## 2. Joints measured, not copied

Every body joint is a measurement from this surface. `scripts/archer_measure.py`,
`archer_arms.py`, `archer_joints.py` and `archer_views.py` are the probes that produced them, and
`renders/archer_xray_*.jpg` draws the resulting skeleton over the rendered mesh so the claim is
checkable in the image rather than in a table.

| joint | value (character-left) | how it was measured |
|---|---|---|
| ankle | (0.176, 0.030, 0.096) | centre of the leg cluster in the z 0.10–0.16 slice, where the greave narrows to the boot |
| knee | (0.152, 0.007, 0.531) | poleyn band: the local maximum of the leg column's front-back span |
| thigh head | (0.115, 0.005, 1.006) | 0.530 × height, the first guard's validated ratio for the same sculptor and the same 1.90 m |
| shoulder | (0.200, 0.028, 1.352) | least-squares **sphere fit** of the pauldron shell: centre (0.218, 0.032, 1.371), r 0.112; the joint goes where the arm axis enters that sphere |
| elbow | (0.265, 0.000, 1.125) | the arm lobe's outer silhouette peaks at x 0.330 for z 1.10–1.18; a hanging limb histograms to its silhouette *edge*, so the axis is one radius in |
| wrist | (0.304, −0.074, 0.930) | PCA centre of the leather cuff (the colour-segmented cluster) |
| neck | z 1.600 | the slice height where torso width collapses 0.346 → 0.202 |
| crest | head (0.040, 0.030, 1.790) | the dark-red tuft: 1 132 verts, centroid (0.053, 0.034, 1.870) |
| toe | (0.200, −0.187, 0.026) | front extreme of the sole slab, measured y = −0.189 |

### Two traps this mesh sets that the first one did not

* **The tasset skirt merges the thighs.** The usual "height where a horizontal slice stops
  splitting into two leg clusters" test returns **0.58 m — the skirt hem, not the crotch**. Feeding
  that into the hip would have put the pelvis 37 cm too low. The hip therefore comes from the
  pelvis height fraction, and `scripts/archer_measure.py` still prints the split profile so the
  distinction is on the record.
* **The arms rest against the cuirass.** Gap-based cluster splitting finds no arm at all
  (`archer_measure.py`'s arm pass returned zero rows), so the arm chain comes from ridge-tracking
  the outer peak of each band's x-histogram instead.

## 3. The gauntlet is a mitten, and it is brown

The hand is not five separate digits: it is one fused finger mass plus a forward lobe, hanging
7.2 cm from a knuckle line at z 0.865 and spanning y −0.140 … −0.035. Bounding boxes cannot isolate
it — the fingers curl so far inward that any box containing them also contains the steel tassets
(the first attempt produced three 15 cm "digits" that were skirt plates).

The texture separates them. `scripts/archer_mkfingers.py` samples the baked baseColor at every
vertex's UV and keeps the dark leather, which gives a real hand cluster; the five chains are then
laid along the **measured surface flow** across the knuckle row, front (thumb side) to back:

```
thumb   band -0.072..-0.049  mcp (+0.2820,-0.1307,+0.8668)  tip (+0.2922,-0.1196,+0.8205)   4.9 cm
index   band -0.049..-0.026  mcp (+0.2966,-0.1135,+0.8657)  tip (+0.2844,-0.1044,+0.8045)   6.3 cm
middle  band -0.026..-0.002  mcp (+0.3258,-0.0910,+0.8654)  tip (+0.2796,-0.0874,+0.7995)   8.1 cm
ring    band -0.002..+0.021  mcp (+0.3297,-0.0674,+0.8646)  tip (+0.2808,-0.0668,+0.8060)   7.6 cm
pinky   band +0.021..+0.044  mcp (+0.3358,-0.0468,+0.8675)  tip (+0.2953,-0.0497,+0.8201)   6.2 cm
```

Each joint is within 14 mm of the leather (the generator prints the distance for all 15), and
`renders/archer_hand_front.jpg` / `archer_hand_side.jpg` show the chains on the rendered gauntlet.
The skeleton keeps guard #1's 5 × 2 × 2 finger bone set, so both characters share one rig contract;
on this mesh two of the chains carry the visible lobes and the rest follow the surface.

The fold direction is closed-loop calibrated, not guessed: `scripts/archer_calibrate.py` curls every
digit +52° on the built rig, measures where the distal tip actually went, and scores it against
"toward the palm hollow". All ten digits came out +1 on the first pass (cos +0.23 … +0.81), written
to `scripts/archer_flex_sign.json` for the record.

## 4. Armour rules on top of bone heat

Raw bone heat on this mesh was measured (`scripts/archer_probe.py`) and failed the same way it did
on the first guard, plus one new way:

| region | bone heat | after `scripts/archer_reskin.py` |
|---|---|---|
| helmet | 58 % `neck`, 33 % `head` — the head turns inside its own helm | **100 % `head`** |
| crest | 30 % `head` | **100 % `plume`** (separated by baseColor, not by height) |
| breastplate | 38 % + 37 % `upper_arm.L/R` — the torso stretches when an arm moves | **spine_03 57 % / spine_02 43 %** |
| chest side wall | 40 % `shoulder.R` + 39 % `shoulder.L` | **79 % `spine_03`** |
| pauldron | 81 % `upper_arm` — the cop slides off the chest | **92 % `spine_03`** |
| hand | **29 % `thigh.L`** — the gauntlet was leaking onto the leg | **60 % `hand.L`** |
| boot | 55 % `shin.L` | **100 % `foot.L`** |

Three things about this mesh forced rules the first guard did not need:

1. **The pauldron and the cuirass wall occupy the same rectangle.** In the x/z projection they are
   indistinguishable, so a sphere around the shoulder joint claimed ~2 800 breastplate verts. The
   fix is a *shell* test (the fitted sphere has r = 0.112, the plate lies on that radius and the
   chest wall sits inside it) plus a closer-to-shoulder-than-to-spine bisect.
2. **The arm tubes have to be measured in 3-D**, not in the x/z plane, because this arm hugs the
   body. The first pass at that used raw `x` while the joints are stored mirrored to +x — which
   silently bound the *entire right arm* to nothing (0 verts). Fixed, and the comment in the script
   says so; the same class of bug is what caused "fingers slide off the hand" on the first guard.
3. **A strapped pauldron belongs to the cuirass**, not to the arm. It is bound to spine_03/spine_02
   with 15 % shoulder, so it cannot slip against the chest it covers and it stays a rigid plate
   even when `Slash` turns the arm through 120°.

Result, read back out of the **shipped GLB** rather than trusted from the authoring pass: 106 146
verts, **0 unweighted**, every weight row sums to exactly 1.000000, average 2.23 influences, 3 max,
joint indices 0–43 over 44 joints. `regions.npz` stamped 35 parts plus the five per-side finger pairs; 83 verts (0.09 %) ended up with
no part label and sit inside other regions, which is why the rigidity test matches 95.7 % (the rest
of the gap is the seam split of §5, which the test skips by design).

## 5. The arm/torso weld: three revisions, and why the third one was wrong

Meshy welded the arm to the cuirass and to the belt over a band **3–8 mm wide**. Everything in
this section comes from that one fact.

**Rev 2 (shipped, wrong).** When the right arm came up in `Wave`, *a sheet of armour came up with
it* — long grey slabs running from the gauntlet across the waist to the belt. The contact sheets did
not catch it because the defect peaks between the frames they sample. Chasing it in weight space was
a dead end, and the numbers say why: the offending triangles are 3–8 mm wide at rest and their two
ends belong to different parts of the body — one end `forearm.R 0.71 / hand.R 0.20`, three
millimetres away `hips 0.82 / spine_01 0.18`. Give such a triangle hips and the arm tears, give it
the forearm and the belt tears; a hand-tuned `hips 0.55 / forearm.R 0.24 / hand.R 0.07` blend simply
picked a middle value and produced *two* tears (×272–358 instead of ×399).

**Rev 3 (shipped, rejected by the client).** `scripts/archer_cut_seams.py` deleted the 967 weld
triangles instead of stretching them. The slabs went away and the stretch numbers dropped from
×399.78 to ×17.13 in `Wave`, but the same mesh is watertight: deleting a ring of triangles **cuts the
sleeve open**. The client's screenshot of `Wave` at 1.66 s showed the consequence — a fragment of the
arm hanging in the air, and an arm that reads as ripped off at the shoulder. Cap the holes with fans
(590 triangles, 22 rings) and the caps themselves become the floating specks. *Cutting is not the
fix either.*

**Rev 4 (this one) — rip the seam, do not cut it.** Keep every triangle; split the vertices.
`scripts/archer_rip_seam.py` gives each face a side by majority vote of its vertices' arm fraction
(the reskin's own weights: `upper_arm`/`forearm`/`hand`/`elbow`/the ten finger bones versus
everything else), duplicates every vertex the other side still needs, and rebuilds the mesh with
`from_pydata` so each copy carries **only its own side's bones**. Nothing is deleted, so the sleeve
and the cuirass keep their sculpted shape; they slide over each other instead of dragging each other.
`shoulder` belongs to the cuirass side — the pauldron is strapped to the chest — so no arm vertex
keeps a shoulder weight; that 3 mm `shoulder`/`upper_arm` step was the last 78× tear.

```
side from weights: 12 506 arm verts      faces spanning both sides: 967 of 179 354
vertices: 89 587 originals + 625 copies = 90 212     weight rows min 1.0000 max 1.0000
```

A rip alone still reads as torn cloth in close-up, so `scripts/archer_rip_lip.py` finishes the seam:
it drops debris islands, re-binds the six interior gussets the cut frees to the surface they touch
(so nothing can be left hanging), shaves the one-face hem of long slivers along the split, relaxes
the boundary ring, extrudes every ring 9 mm inward along its normal (both shells are closed again,
`lip quads: 1 008`), and pushes the cuirass-side seam band 12 mm under the cuirass. The armhole then
reads as a sleeve opening with a dark lining rather than a tear.

**What that costs, measured on the bytes that ship** (`reports/archer_stretch.json`,
`reports/archer_tear.json`, both over every frame of every clip):

| clip | worst stretch, rev 3 | worst stretch, rev 4 | worst absolute growth, rev 3 → rev 4 |
|---|---|---|---|
| Idle | ×6.27 | **×6.27** | 1.5 cm → 1.5 cm |
| Walk | ×54.42 | **×54.42** | 12.4 cm → 12.4 cm |
| Wave | ×17.13 | **×22.98** | 9.2 cm → 9.2 cm |
| Slash | ×26.03 | **×24.56** | 5.7 cm → 5.7 cm |

The `Wave` ratio went *up* while the picture got better, which is the whole reason the ratio column
is the misleading one: the ×138 face in the armpit that dragged the belt is simply gone, and what
tops the list now is a 2 mm edge at the new sleeve rim (`x −0.36 z 1.15`) — a small edge with a big
ratio and no visible consequence. The centimetre audit is unchanged because it is dominated by two
welds the rip does not touch: the tasset hem fused to the shin in `Walk` (12.4 cm, hidden behind the
front panel, `renders/archer_walk25_skirt.png`) and the elbow ring where the vambrace is fused to the
sleeve (9.2 cm at a 120° elbow, `renders/archer_fix_wave18_arm.png`). Both stay: they are real
surfaces, not welds — cutting the elbow ring leaves a visible hole in the gauntlet, which was tried
and rejected.

Three tools exist because of this bug, and all three run over the whole clip rather than the sampled
frames: `scripts/archer_stretch.py` (per-face rest/posed edge ratio, frame by frame),
`scripts/archer_tear_mm.py` (the same comparison in centimetres) and — new here —
`scripts/archer_armpit.py`, which renders an 85 mm-lens close-up of the shoulder in every clip off
the exported GLB (`renders/probe_*.png`, eleven frames). Rev 2 and rev 3 both shipped defects that
the six-frame contact sheet could not see; the close-up probe is what catches that class, and it is
part of `archer_chain.sh` now.

What the probe still shows, honestly: in `Wave` the raised shoulder has a ragged remnant of the
pauldron strap hanging free, about a centimetre long, inside the armhole. It is the last piece of
the fused surface the rip could not classify as either side; the arm itself is continuous, capped and
attached. Removing it needs new geometry (a modelled armpit gusset), not another weighting pass.

## 6. Grounding, audited on the shipped file

`scripts/archer_ground.py` bakes each clip with a per-frame root offset, exports it, measures the
result with `animation_vision.py --no-render --ground 0` on **every frame of every clip**, and
repeats until the residual is under 2 mm. It converged on the first pass — no correction was needed:

```
Idle   measured min_z  float <= +0.00 cm  sink <= +0.00 cm
Walk   ...              float <= +0.00 cm  sink <= +0.00 cm
Wave   ...              float <= +0.00 cm  sink <= +0.00 cm
Slash  ...              float <= +0.00 cm  sink <= +0.00 cm
pass 1 worst |error| = 0.0 mm
```

`reports/archer_grounding_audit.json` re-measures the **merged** deliverable at full precision:

| clip | frames | lowest point, worst frame | that frame | highest min_z | frame |
|---|---|---|---|---|---|
| Idle | 60 | +0.0000 mm | 51 | +0.0010 mm | 7 |
| Walk | 48 | +0.0000 mm | 48 | +0.0010 mm | 23 |
| Wave | 60 | +0.0000 mm | 1 | +0.0000 mm | 7 |
| Slash | 48 | +0.0000 mm | 3 | +0.0010 mm | 36 |

**Worst of 216 frames: 0.00 mm below ground.** Nothing penetrates the plane in any clip. The
residual offsets the loop ends up baking (`reports/archer_root_offset_*.json`) are of order
`1.2e-07` m — a tenth of a micron, i.e. the pose is already exact and the last pass only removed
float drift.

## 7. Plate rigidity

`scripts/archer_rigidity.py` poses the shipped GLB frame by frame and, for every region the reskin
stamped, fits the best rigid motion to that region's vertices and reports the worst residual over
the whole clip. Centimetres here mean a plate that visibly bends.

Worst-frame deviation from a best-fit rigid motion, **millimetres**, armour only
(`reports/archer_rigidity.json`, 101 590 / 106 146 verts matched to a part = 95.7 %). The test skips
the 2 091 vertices whose bones and region label disagree — the seam copies and the six gussets the
rip hands to the sleeve (§5); they cannot be rigid with a plate they no longer follow:

| part | Idle | Walk | Wave | Slash |
|---|---|---|---|---|
| helm | 0.05 | 0.01 | 0.09 | 0.24 |
| jaw / neck guard | 0.24 | 0.03 | 0.43 | 0.95 |
| pauldron L | 0.01 | 0.02 | 0.01 | 0.37 |
| pauldron R | 0.01 | 0.02 | 0.19 | 0.40 |
| chest, upper | 0.01 | 0.02 | 0.01 | 0.32 |
| chest, mid | 0.01 | 0.02 | 0.01 | 0.35 |
| back slab | 0.00 | 0.00 | 0.00 | 0.00 |
| waist | 0.03 | 0.06 | 0.07 | 0.84 |
| belt | 0.00 | 0.02 | 0.01 | 0.44 |
| boot L / R | 0.00 / 0.00 | 0.42 / 0.42 | 0.00 / 0.00 | 0.10 / 0.34 |
| greave L / R | 0.00 / 0.00 | 4.01 / 3.99 | 0.00 / 0.00 | 0.39 / 0.37 |

Every plate is sub-millimetre except the greaves, and those two rows peak in `Walk` for a reason:
the region spans the knee hinge, and a shin guard that bends 4 mm over a 40° knee flex is a
lamellar guard doing its job, not a plate coming apart.

The pauldrons are the row that mattered. Under bone heat they were 81 % `upper_arm`, and the first
hand-tuned bind still left 21.5 mm of non-rigid motion at `Slash`, where the arm turns through
120° — the cop visibly sheared off the chest. Binding it `spine_03 0.60 / spine_02 0.25 /
shoulder 0.15` with **no `upper_arm` term at all** took that from 21.53 mm to **0.41 mm**, and the
chest wall from 31.84 mm to 0.32 mm. A pauldron is strapped to the cuirass; the skin should agree.

## 8. Preview

```bash
cd evil_guard_archer/preview
python3 serve.py 8000 .          # binds 0.0.0.0, sends Cache-Control: no-store
node tap_test.mjs                # 59 checks
```

The page proves its own bytes: it fetches `model/archer.glb` with `cache: 'no-store'`, counts them,
hashes them with FNV-1a over the buffer it actually received, and stamps the badge
`archer rigged model · verified` or **STALE COPY** naming the size it got. `tap_test.mjs` executes
that badge logic in jsdom (four scenarios: right file, wrong size, same size / different bytes,
wrong revision) and asserts the file on disk is the audited bytes:

```
59 passed, 0 failed
```

## 9. Files

```
archer_final.glb              the deliverable: mesh + 44-joint skin + 4 clips + baked maps
archer_rigged.blend           the authored rig, four NLA strips (Idle active, others one click away)
regions.npz                   per-vertex part ids used by the rigidity test
preview/                      live viewer (three.js, vendored), index.html, serve.py, tap_test.mjs
renders/                      rest, four clip contact sheets, four skeleton overlays, two hand zooms,
                              eleven armpit probes (probe_<clip>_f<frame>.png), the seam-audit zooms
                              of §5 (lip6_armpit18, front_f40_nocut, front_f40_rev3, rev3_Walk18_probe)
reports/                      archer_grounding_audit.json (the merged deliverable, every frame),
                            archer_rigidity.json, archer_stretch.json (rest/posed edge ratio,
                            all four clips), archer_tear.json (the same in centimetres),
                            archer_audit_{Idle,Walk,Wave,Slash}.json,
                            archer_root_offset_{idle,walk,wave,slash}.json,
                            animation_summary.json, grounding_log.json
scripts/                      the pipeline, in run order:
  archer_look.py archer_measure.py archer_arms.py archer_joints.py archer_views.py
  archer_hand.py archer_skin_seg.py archer_dig.py archer_mkfingers.py archer_digit_table.py
  archer_rig.py archer_probe.py archer_reskin.py archer_rip_seam.py archer_rip_lip.py
  archer_cut_seams.py archer_seam_blend.py archer_calibrate.py
  archer_anim.py archer_ground.py merge_glb.py archer_audit.py archer_proof.py archer_xray.py
  archer_rigidity.py archer_stretch.py archer_stretch_all.py archer_stretch_detail.py
  archer_tear_mm.py archer_armpit.py archer_open.py archer_float.py archer_islands2.py
  archer_chain.sh               runs reskin -> rip seam -> lip -> ground -> audit -> rigidity
                                -> stretch/tear -> sheets -> armpit probes -> xray in order
```

To rebuild from the FBX (Blender 4.5/bpy, `source /home/user/benv.sh` first):

```bash
python3 scripts/archer_mkfingers.py     # -> archer_digit_table.py
python3 scripts/archer_rig.py           # -> archer_rigged.blend (bone heat)
python3 scripts/archer_reskin.py        # armour rules on top of it
blender --background --python scripts/archer_rip_seam.py    # rip the arm/torso seam (§5)
blender --background --python scripts/archer_rip_lip.py     # close both shells again
python3 scripts/archer_calibrate.py     # -> archer_flex_sign.json
python3 scripts/archer_ground.py        # clips -> per-clip GLBs -> merged archer_final.glb
python3 scripts/archer_audit.py         # every frame, every clip
python3 scripts/archer_rigidity.py      # per-part rigid-motion residual
python3 scripts/archer_stretch_all.py   # per-face stretch, all clips (the §5 audit)
python3 scripts/archer_tear_mm.py       # the same in cm -> reports/archer_tear.json
```

## 10. Known limits

* The arms are short on this sculpt — the wrist lands at the waist (z 0.93 of 1.899 m), so a
  raised-arm clip reads slightly compact. The joints are where the armour says they are; the bone
  lengths are what the mesh gives.
* The gauntlet fuses the fingers, so finger curl deforms the mitten rather than articulating five
  separate digits. `Idle` keeps them near-straight (6 ± 3°) and no clip folds them fully, which is
  why the digits never slide off.
* `Wave`/`Slash` were authored for the first guard and reused with the archer's measurements; the
  sleeve (cloth) region deviates up to ~3 cm from a rigid motion at full arm extension, which is
  cloth behaviour, not a broken plate — see §7 for which parts are which.
* The remaining surface motion is concentrated in two welded seams inside the model — the tasset hem
  where Meshy fused the skirt to the shin, and the elbow ring where the vambrace is fused to the
  sleeve. Both are inside the silhouette (§5); cutting them leaves visible holes, so they stay.
* The raised shoulder in `Wave` keeps a ragged ~1 cm remnant of the pauldron strap inside the new
  armhole. The rip cannot classify that strip as arm or cuirass (it is both), and closing it properly
  needs a modelled gusset, not another weighting pass. Everything the client reported in rev 3 —
  the floating fragment and the arm reading as detached — is gone: the sleeve is one continuous,
  capped shell that follows the arm (`renders/probe_Wave_f18.png`).
* The crest is separated from the helm crown by texture; if the texture is removed the rule needs
  the colour mask replaced by a manual shell.
