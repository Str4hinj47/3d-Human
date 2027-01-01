# Evil King's Guard — Blender rig + test animations

Everything here was built from the model in Google Drive (`Knight game` → `Evil_guard`),
driven through the user's own Blender vision tool (`blender-vision` / `animation_vision.py`).

## Result

| item | value |
|---|---|
| source mesh | `Meshy_AI_Evil_Kings_Guard_20261228_image-to-3d-texture.fbx` — 87,712 verts / 175,540 tris, no rig |
| armature | `EvilGuard_Rig`, 44 bones (24 body + 20 finger) (root, hips, 3 spine, neck, head, plume, 2× shoulder/upper_arm/forearm/hand, 2× thigh/shin/foot/toe) |
| skinning | bone-heat weights on a 20k decimated proxy, transferred to the full mesh — 100 % coverage, ≤4 influences, avg 2.83 |
| clips | `Idle` (60 f), `Walk` (48 f), `Wave` (60 f), `Slash` (48 f) @ 24 fps |
| grounding | worst case across all 216 audited frames: **1.73 mm** below the floor (Slash lunge), Idle/Wave under **0.6 mm**, no frame floats above **0.1 mm** |
| deliverables | `evil_guard_final.glb` (also uploaded to Drive), `Evil_Kings_Guard_rigged.blend` (uploaded to Drive) |

## Files

- `scripts/guard_rig.py` — FBX load, soles to Z=0, measured bone layout, bone-heat skinning, weight cleanup.
- `scripts/guard_anim.py` — FK pose driver, foot-grounding bake, per-clip GLB export (`ONLY_CLIP=Idle` etc.).
- `scripts/merge_glb.py` — merges the four single-clip GLBs into one file (concatenates BIN chunks, reindexes accessors/bufferViews).
- `scripts/grounding_loop.py` — bake → export → audit with `animation_vision.py` → correct the root offset; converges in 2 passes.
- `scripts/calibrate.py` — measured the export's offset→height gain (exactly 3.0).
- `reports/grounding_audit.json` — authoritative per-frame ground clearance (mm) for all 4 clips.
- `reports/root_offset_*.json` — the converged per-frame root offsets that make the feet plant.
- `renders/evil_guard_animation_proof.jpg` — the four clips, three camera angles each.
- `preview/index.html` — three.js viewer (clip buttons, scrub, speed, skeleton overlay, contact shadow).

## Third bug (the one that broke the arms, armour and the crest)

`RigDriver.apply()` wrote each bone's world matrix parent-first, but Blender resolves a
`pose.bones[n].matrix` assignment against the parent's *current* evaluated state. Without a
`view_layer.update()` between bones, the error compounded down the chain: measured at
**17.9 cm / 27° of drift** by the time it reached the plume. That is what made the arms
splay, dragged the breastplate with them, and flung the crest sideways. With the update in
place the drift is **0.00 cm / 0.04°**.

## Fourth bug: bone heat is wrong for plate armour

Bone heat leaked through the armpits and the thin armour shells. Measured before/after:

| region | before (bone heat) | after (armour rules) |
|---|---|---|
| helmet | neck 86% / head 10% | **head 91%** |
| breastplate | shoulder.L 33% + shoulder.R 32% | **spine_03 62% + spine_02 32%** |
| pauldron | upper_arm 73% | **shoulder 91%** |
| crest tail down the back | spine_03 56% | **plume 83%** |
| tassets | thigh + forearm.R 10% | hips/thigh only |
| avg influences | 2.82 | 2.01 |

Rules live in `scripts/guard_reskin.py` (distance bands to the joint chain in the x/z plane,
first-match-wins so a shell never splits). It re-runs from the untouched bone-heat backup
(`evil_guard_rigged_boneheat.blend`), so it is idempotent.

## Fifth bug: the shoulder joint was in the armpit

You spotted this one: the clavicle/shoulder bone crossed at armpit height. Measured against the
mesh, the old joint sat at z = 1.255 while the cop shell's centre of curvature is at
**(0.278, 0.039, 1.322)** with r = 0.10 and the pauldron dome tops out at z = 1.50. The humerus
was also only 0.214 m long against a 0.233 m forearm - anatomically inverted.

New joint: **(0.270, 0.025, 1.360)** (both sides), clavicle from (0.055, 0.020, 1.400).
Humerus becomes 0.281 m vs forearm 0.233 m - ratio 1.21, correct.

The cop plate was also being stolen by the arm band, so the pauldron capsule in
`scripts/guard_reskin.py` was re-anchored to the joint (radius 0.115, z > 1.26, 100 % shoulder
instead of a 78/22 shoulder/arm blend).

### Rigidity measured on true part boundaries

`scripts/rigidity_true.py` maps each vertex to the part the rebinder assigned it
(`export/regions.npz`, matched into the GLB by position: 100 252 / 102 181 verts) and fits the
best rigid motion to that part. Deviation, worst frame, mm:

| part | before | after |
|---|---|---|
| upper_arm.L | 21.8 / **94.6** / 36.3 / 11.7 (Idle/Slash/Walk/Wave) | 0.1 / **2.0** / 0.6 / 0.0 |
| pauldron.L | 0.2 / 3.6 / 1.3 / 0.0 | **0.0 all clips** |
| pauldron.R, hand, chest, helm, plume | ~0 | ~0 |
| elbow.L (bend region, expected to flex) | 0.5 / 7.1 / 2.1 / 0.2 | unchanged |
| greave.L (knee band) | 0.0 / 0.5 / 4.6 / 0.0 | unchanged |

So the upper-arm plate was stretching **9.5 cm** at the worst frame of Slash; it is now 2 mm.
X-ray proof of the joint move: `renders/shoulder_joint_ab.jpg`.

Grounding was re-audited after the change (feet are bound purely to leg bones, so it did not
move): Idle -0.04 mm, Walk -1.14 mm, Wave -0.60 mm, Slash -1.73 mm worst case, no frame above
+0.21 mm. Contact sheets: `renders/v6_*.jpg`.

## Sixth change: finger skeleton + the preview buttons

**Buttons not clickable on mobile.** `div.hint` was `position: fixed; right: 18px; bottom: 16px` and
declared *after* `#clips` in the DOM with no `pointer-events: none`, so on a phone-width viewport its
text box lay directly across the clip buttons and swallowed the taps (desktop never hit it because the
bar is centred and the hint is right-aligned). Fixed by making the hint inert, giving every interactive
panel an explicit `z-index` above the canvas, and adding a small-screen layout (`max-width: 820px`,
`max-height: 620px`): panels stack instead of overlapping, clip buttons get `min-height: 40px` tap
targets, the bottom row respects `env(safe-area-inset-bottom)`, and the desktop-only "keys 1-4" hint is
hidden on touch layouts. Model URL is cache-busted to `?v=5`.

**Fingers.** The gauntlet has four modeled fingers plus a thumb, each with two phalange plates, but the
original rig had only `hand.L/R`. The digits are separate enough to see but they *touch*, so y-clustering
found one blob; the layout was recovered from the lowest z reached per y-window, which resolved five
columns, and the base/tip of each was measured directly:

| digit | MCP | tip | length | direction |
|---|---|---|---|---|
| thumb | (0.478,-0.146,0.931) | (0.519,-0.142,0.876) | 0.056 | (0.61, 0.06,-0.79) - angles out |
| index | (0.521,-0.124,0.930) | (0.526,-0.126,0.866) | 0.058 | straight down |
| middle | (0.527,-0.106,0.931) | (0.530,-0.107,0.865) | 0.058 | straight down |
| ring | (0.534,-0.090,0.931) | (0.531,-0.092,0.867) | 0.057 | straight down |
| pinky | (0.538,-0.066,0.930) | (0.535,-0.069,0.880) | 0.043 | straight down |

`scripts/fingers.py` holds that table and emits `thumb/index/middle/ring/pinky_01/_02` for both hands -
**20 new bones, 44 joints total**. Weights are per-vertex along the digit axis: knuckle blend into
`hand` over the first 12 %, then a smoothstep split `*_01` -> `*_02` between 38 % and 72 % of the length.
The digit bands are bound *before* the hand band so the first-wins mask keeps them.

Isolated curl test on the shipped GLB (same body pose, camera and light, only finger bones driven):
mean tip travel **26-30 mm** per digit (**48-58 mm** at the outer tip), palm residual **0.43 mm**, forearm **0.5 mm** - the flex is in the
fingers, not leaked into the hand. Clips drive them: Idle 6-9 deg, Walk 13, Wave 3 (open hand),
Slash 20 -> 62 at impact. Renders: `renders/finger_skeleton.jpg`, close-ups `renders/hand_zoom.jpg`.

## Proof it is fixed: armour rigidity, before vs after

Metric: fit the best rigid motion to each armour region's vertices (rest pose vs evaluated pose,
real glTF import + skinning of the shipped file) and report the worst vertex deviation in mm.
True plate armour should read ~0. Numbers from `reports/rigidity_report.json`.

| region | before (worst clip) | after (worst clip) |
|---|---|---|
| crest | **49.9 mm** | **0.0 mm** |
| helmet | 14.5 | 2.8 |
| breastplate | 16.7 | 4.0 |
| pauldron L / R | 15.4 / 21.4 | 2.6 / 8.7 |
| upper arm | 25.0 | 4.8 |
| forearm | 10.4 | 0.4 |
| tassets | 36.2 | 6.3 (skirt - flexing is correct) |
| greave | 1.6 | 0.2 |

## Two bugs worth remembering

1. **Four live NLA tracks superimpose** (fixed). With all four clips on unmuted tracks the exporter
   bakes a *blended* pose, so the exported curves had nothing to do with the authored clips
   (Idle ±0.1 cm but Wave −11 cm and Slash +34 cm). Fix: bake one clip per run and merge the
   GLBs; in the `.blend`, keep one track unmuted and the others muted.
2. **Connected bones cannot carry translation.** Only the root bone may hold the grounding
   offset; pushing it down the chain gets clamped by the parent/connect logic and scrambles
   the export. And the offset maps to the model's height with a gain of 3, so corrections
   must be divided by 3.

## Reproduce

```sh
source /home/user/benv.sh                       # bpy 5.0.1 + stub GL libs
cd /home/user/work
python3 guard_rig.py                            # -> evil_guard_rigged.blend
python3 grounding_loop.py                       # bakes, audits, merges -> export/evil_guard_final.glb
python3 -m http.server 8000 --bind 0.0.0.0 -d /home/user/work/preview    # live preview
```

Audit a clip the way a game engine would see it:

```sh
PYTHONPATH=/home/user/blender_vision BLENDER_PATH=/home/user/blender_vision/blender \
python3 /home/user/blender_vision/animation_vision.py export/evil_guard_final.glb \
  --clip Walk --frames 1:48:1 --no-render --ground 0 --output renders/audit_Walk
```

## Seventh change: the fingers were skinned to the wrong hand

Reported as *"his fingers are sliding off his hand while idle, and the skeleton is off
because of it"* - and it was worse than the fingers.

**Root cause.** The per-side skinning masks in `scripts/guard_reskin.py` were built from
`ax = |x|`, which is correct for *distance* tests (one code path serves both arms) but
wrong for the *masks themselves*: a `|x|` band is symmetric, so the `L` pass matched the
right arm's verts too, and with the first-wins `taken` mask it claimed them. Measured on
the shipped file:

| dominant group | verts | on the left | on the right | wrong side |
|---|---|---|---|---|
| `upper_arm.L` | 8630 | 4308 | 4322 | **50.1 %** |
| `forearm.L` | 3161 | 1600 | 1561 | 49.4 % |
| `hand.L` | 1598 | 497 | 1101 | 68.9 % |
| `upper_arm.R` | 55 | 0 | 55 | - |
| `hand.R`, `index_01.R`, `pinky_02.R` | 0 | - | - | never bound at all |

So the entire right gauntlet and forearm were bound to the **left** arm's bones, and the
right hand's finger bones had no vertices at all. Idle sways the arms and curls the
fingers, so the right hand's skin followed the left hand's joints: the digits slid off
their own hand and the drawn skeleton (which shows the real joint positions) stopped
matching the surface. Fix: `this = (x * sgn) > 0` ANDed into every per-side mask
(`out`, `cop`, and the digit bands). After the fix every mirrored group is 0.0 % wrong-side.

**Second bug: the thumb chain was 132 mm away from the thumb.** The first finger table
was built from constant-`y` windows, but the knuckle row runs diagonally
(`ROW = (0.80, 0.60, 0)`), and the thumb of this gauntlet sticks out *sideways* (nothing in
its window hangs below z = 0.924, while the fingers reach 0.865). Its chain therefore sat
inside the index finger. `scripts/digit_measure2.py` now re-measures every digit from its
own surface - plate above `z = 0.945` excluded, digits split into bands along `ROW`,
each joint taken from the centroid of its own slice - and regenerates `fingers.py`.
Validation of the rebuilt rig (`scripts/finger_verify.py`):

* placement: all 40 finger joints match the measured chain to < 0.5 mm
* segmentation: verts dominated by a digit hug its chain - median 9.3-13.4 mm
* flex direction: calibrated closed-loop (`scripts/finger_calibrate.py`), because the roll
  axis puts a bone's local X on the measured hinge *up to sign*, and that sign is not
  predictable from the axis. All 10 digits now fold toward the grip:
  thumb +0.98, pinky +0.83, ring +0.42, index +0.39, middle +0.28, each `.R` identical to
  its `.L` (the mirror is consistent)
* leak control: at curl(52 deg) the palm plate and all **86 481** non-finger verts move
  **0.000 mm** - the flex is confined to the digits

## Preview operability - what could and could not be verified

`preview/index.html` was audited statically (computed layout of every element that sits over the canvas)
and the served bytes re-fetched to confirm the patch is live. There is no browser automation in this
environment, so **no synthetic tap was performed**: the click bug is fixed by construction - the only
element that could overlap the buttons is now `pointer-events: none`, and the small-screen layout removes
the overlap geometrically - rather than by observing a tap land. If a button still will not respond, the
next thing to check is the WebGL context (the loader gate hides the bar only on success) rather than CSS.

### Re-check after the mirror-frame fix (the numbers on the delivered file)

The first rebuild still had a bug: the axial knuckle->tip blend projected the vertex
against joints given in the mirrored `|x|` frame while using the signed vertex position, so
every `.R` digit saturated against a `.L` joint set - `index_01.R` and `index_02.R` ended up
with **zero** bound vertices and the other right digits collapsed onto one phalanx. Using
`XZc` for that projection fixes it. On the delivered GLB (md5 `21fa1d2d`, 17 006 012 B):

| finger joint | verts bound (w>0.10) | wrong-side verts |
|---|---|---|
| thumb L / R | 51 + 60 / 61 + 64 | 0 |
| index L / R | 80 + 90 / 90 + 103 | 0 |
| middle L / R | 57 + 83 / 76 + 94 | 0 |
| ring L / R | 78 + 89 / 75 + 91 | 0 |
| pinky L / R | 44 + 48 / 60 + 58 | 0 |

`upper_arm.L/R`, `forearm.L/R`, `hand.L/R` are each 0.0 % wrong-side; only genuinely
bilateral bones (`hips`, `spine_*`, `head`, `plume`) span both sides, by design.

Grounding is unchanged by the skinning work - audited on the merged deliverable, every
frame (`--ground 0`): Idle float -0.000 / sink -0.039 cm, Walk +0.021 / -0.255,
Wave -0.000 / -0.060, Slash -0.000 / -0.583 cm, 216 frames total. Isolated curl on the
rebuilt rig: thumb 17.6 mm mean / 35.3 mm tip, middle 14.3 / 39.4, ring 13.6 / 39.9,
pinky 9.9 / 25.7, index 8.7 / 21.7 mm, with **palm residual 0.00 mm and forearm 0.00 mm**
- before the side fix the palm control could not be trusted because the right arm was
moving with the left.

## Eighth change: light background, and why the buttons never worked

**The clip buttons were under the platform toolbar.** Two earlier CSS fixes could not have
worked: `#clips` was docked to `bottom: 14px`, and on a phone the preview/browser chrome
draws a toolbar pill in exactly that band, *outside my document* - no `z-index` in my page
can beat a sibling of the iframe. The screenshot is what proved it: the clip labels render
ghosted behind the toolbar. Fix: every control now lives in one container `#ui` that is
`pointer-events: none` (so it can never eat a canvas drag) with each panel opting back in,
and on `max-width: 860px / max-height: 640px` all panels become `position: static` inside a
**top-anchored, scrollable column** - the bottom band is left completely empty. Desktop
keeps the original centred bottom dock.

Taps are handled on `pointerdown` *and* `click` with a 500 ms de-dupe, because some mobile
browsers deliver only one of the two, or cancel `click` after a scroll-ish touch. Two bugs
were caught by `preview/tap_test.mjs` (jsdom, run against the delivered file verbatim):

* `let last = 0` in the de-dupe meant `performance.now() - last < 500` was true for the
  **first tap after load** - the very tap being tested was swallowed. Now `-1e9`.
* `applyTheme()` read `skeletonHelper` before its `let` line, a temporal-dead-zone
  `ReferenceError` that would have killed the whole module before anything rendered.

`node preview/tap_test.mjs` -> **24 passed, 0 failed**: exactly-once tap semantics, click-only
fallback, inert container, no `transform/filter` on it (which would re-anchor the absolutely
positioned panels), no bottom-anchored control in the phone layout, >= 46 px targets,
keys 1-4 and L, plus the tap-on-model fallback below (a tap is < 250 ms and < 10 px, so an
orbit drag never switches clips, and a long press never does either).

**Light background.** A `light / dark` toggle in the header (key `L`), remembered in
`localStorage`, defaulting to the OS `prefers-color-scheme`. It switches the scene together,
not just the CSS: background + fog `#0d0f13 <-> #e9edf3`, grid, the stage disc, hemisphere
light and rim, tone-mapping exposure `1.05 <-> 0.98`, contact-shadow opacity `45% <-> 26%`,
and the skeleton line colour `#54d98c <-> #0f6bb4` so joints stay legible on white.
See `renders/theme_option.jpg`.

## Ninth change: static controls, a self-reporting page, and what is still unproven

A third layout pass was not enough, so this version removes the guesswork instead of adding
another theory.

* **The clip buttons are static HTML**, not created by JS. "There are no buttons" and "the
  buttons do nothing" are now different, separately diagnosable states; if the module dies
  the buttons are still on screen.
* **A diagnostic line is drawn in the UI**: `taps N · last touch: #id @x,y · module ok · 4 clips`
  (or `JS ERROR: …`, or `model failed: …`). Touches are counted on `window` in the capture
  phase. If a tap leaves `taps` at 0, the touches are not reaching this document at all -
  which is an outer-toolbar / iframe problem, not a handler problem - and that is now
  readable on the device instead of guessable from here.
* **Phone layout is one top column, clip row first**, 48 px targets, options collapsed behind
  a `view` chip, stats collapsed to one line - reachable without scrolling, and the bottom
  band stays empty for the browser/preview toolbar.
* **Two ways in that do not use the buttons at all**: a tap on the model cycles clips
  (< 250 ms and < 10 px, so orbiting never triggers it), and an `auto` chip cycles them on a
  timer. Both are reachable while the buttons are being diagnosed.
* Taps are taken on `pointerdown`, `touchstart` **and** `click` with a 500 ms de-dupe.

`node preview/tap_test.mjs` -> **34 passed, 0 failed** against the delivered file.

Still not proven: no browser exists in this sandbox (the Chromium download is outside the
network allowlist), so no real tap has been observed. Everything verifiable in code is
verified; what is left needs one look at that diagnostic line on the phone.

## Tenth change: the poleaxe he carries

The reference shows a poleaxe - crescent blade, tall top spike, rear fluke, riveted langets,
metal shoe - held in the right hand with the shaft raking to the ground. It is modelled from
scratch (`scripts/axe_geom.py`, `scripts/axe_design.py`) rather than borrowed, because nothing
in the source FBX has a weapon.

**Shape.** `loft()` sweeps sections along a path; `blade_solid()` fills the blade silhouette
with an ear-clipping triangulation and adds a rim band, which is what gives a real bevel
instead of a zero-thickness leaf. Two outline points are inset to knock actual chips out of
the cutting edge - a normal-map nick on an otherwise perfect silhouette is what gives a weapon
away as CG. The beak is a broad chisel fluke, not a hook.

**Length.** 1.925 m, of which 912 mm hangs below the fist and 920 mm rises above it. That
split was measured, not guessed: with 88 mm more haft below the grip the ferrule dragged
63 mm through the floor on 10 frames of the slash, so the length moved to the top spike.
The cost is honest and stated: at rest the butt plate floats 10.6 cm above the floor instead
of touching it. Rigid binding plus fixed animations cannot give both.

**Materials.** Three procedural shaders - forged steel, worked iron, oiled hickory - each
reading a per-vertex `wear` attribute, so ground edges come out bright and smooth while the
bodies stay dark and rough. Baked to one 2048 atlas: baseColor (JPEG), ORM
(R=occlusion, G=roughness, B=metallic) and a tangent normal map.

**Binding.** Its own mesh and node under `EvilGuard_Rig`, skinned 100 % to `hand.R`
(joint 25 -> node 27). The mesh data is pre-compensated by `rest @ posed^-1`, so the weapon
lands exactly where the carry pose was fitted: re-evaluating the shipped GLB with the numpy
rig reproduces Blender's evaluated mesh to **0.000001 m** on 12 frames across all four clips.

**Verification, all of it read back out of the shipped GLB**

| check | result |
| --- | --- |
| skin deviation vs Blender, 12 frames / 4 clips | 0.000001 m worst |
| weapon below the floor, 216 frames | none (worst +13 mm, Slash f8) |
| feet, animation_vision every frame | worst -0.58 cm (Slash f15), unchanged by the weapon |
| haft through the fist | inside the hand volume for the full 20 cm sampled; finger pads ~3 mm off the wood |
| sword on the belt | none exists in the source mesh, so nothing had to be removed |

Four bugs found and fixed on the way, each one silent:

* `np.dtype('u8')` is **uint64** in numpy. Joint indices were written 8 bytes wide under an
  `UNSIGNED_BYTE` accessor, so most vertices fell back to joint 0 and the weapon tore into
  shards. Be explicit: `np.dtype('<u1')`.
* The stored `inverseBindMatrices` already *are* inverse-bind matrices. Inverting them again
  (the right move when you want the joint's rest frame) threw the weapon 1.6 m across the room.
* A `DIFFUSE` bake returns black for `metallic = 1` shaders. Base colour and roughness have to
  be pulled through an Emission.
* Assigning `object.active_material` **replaces** that slot's material. Doing it inside a bake
  helper silently reassigned every steel face to the wood shader.

The preview loads the same bytes with `?v=8` and builds a small procedural sky through PMREM -
without an environment a metal weapon renders black.
