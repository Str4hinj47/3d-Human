# Build plan and pipeline

## How the deliverable is made

Every step reads the previous step's *file*, so any number in `STATUS.md` can be regenerated
from the shipped GLB alone. Run from `/home/user/work` after `source /home/user/benv.sh`
(the `bpy` module is the renderer; `blender_vision/blender` is the audit wrapper).

```
Meshy source FBX
  └─ guard_rig.py        bones measured from the mesh, bone-heat skin, 44 joints
     guard_anim.py        FK pose driver, per-clip export
     grounding_loop.py   bake → export → animation_vision audit → root offset, 2 passes
     merge_glb.py         one file, four clips                     → carry base
  └─ carry_pose3.py      random-restart solver over carry_pose2.py's cost   → export/carry_sets_h.json
     carry_ship.py        patch an arm set into the base, render 3 views per set
     grip_curl.py         curl the digits about their own hinge axes, propagate to children
                          (h2 arm + 45/30 curl)                    → export/carry_v4.glb
  └─ axe_design.py       parametric poleaxe: haft loft, langets, rivets, blade, beak, spike
     axe_mat.py          bakes 5 × 2048 maps (baseColor/normal/ORM/emissive-ish wear)
     axe_build.py        mesh + bind to hand.R                      → export/axe_bind.npz
     axe_dump.py         skin deviation vs Blender + per-frame floor sweep + orientation print
     axe_glue.py         append the axe primitive to the carry file → export/evil_guard_axe.glb
     axe_stamp.py        write the build record into asset.extras   → rev N
     blend_ship.py       the matching .blend
  └─ axe_final_rend.py / hand_look.py / ab_rend.py   the visual evidence
     animation_vision.py (the user's tool)           the grounding audit
     preview/tap_test.mjs                            60 checks against the served bytes
```

## The order the user set, and where each item stands

1. **Wrist + grip first** — done as far as the source hand allows (H1 met, H2 partial).
2. **Axe head second** — open. That is the next real work, and it is a geometry job in
   `axe_design.py`, not a texture job:
   - blade silhouette from the front must read as a crescent with a distinct ground edge, not a
     pale fan: widen the tip-to-hinge arc, thin the belly, keep `dome ≤ 0.02` so it stays planar;
   - beak needs a longer, tapered profile rather than a stubby wedge;
   - spike base should blend into the socket (currently a visible step);
   - close-range steel: add edge-highlight wear and a faint forge texture along the bevel.
3. **A fist that can hold it** — needs new hand geometry, i.e. the user's `refmodel` option:
   model a closed gauntlet fist around a 34.8 mm bar and bind it (either replace the source
   hand mesh locally, or extend it with bridging geometry at the wrist so the animation still
   drives it). Until then H2 and H3 cannot be fully met, and I should keep saying so.

## Things that must not be retried (each cost a round trip)

- `abs(dot(…))` as an alignment score — ships the weapon upside down (it happened).
- Fitting the shaft to a PCA "grip axis" of the finger tips, or rotating fingertips about the
  shaft axis (that is a swing, not a grip).
- Optimising `thumb_up` together with spike-up — geometrically contradictory in this rig.
- Sinusoidal loft wobble on the haft (reeded it into a curtain pole); keep lobing ≤ 1.2 mm and
  put the variation in the normal/roughness maps instead.
- Flat straps at a fixed y offset on a tapered shaft — sample `shaft_r_at_z(z)`.
- `blade_solid(dome=0.16)` — bulges the blade out of its plane into a pillow.
- Trusting `grip_check.py`: it poses with `Wm[joint]` instead of `Wm[int(jn[i])] @ ibm[j]`, so
  its numbers are invalid. `grip_fit2.py` is the correct one.
- Longhaft + floor clearance: more than 0.98 m below the fist breaks the floor on the Slash.

## Open verification

- The user has not yet confirmed the buttons work with the geometric tap layer and
  `cache: 'no-store'`. The decisive unknown is whether their taps arrive at all — the `#diag`
  line now reports taps, target, the clip row's rect and the viewport, plus the build verdict,
  which distinguishes "handler broken" from "viewer is zoomed" from "stale file".
