# Build status — rev 12

Supersedes rev 4…11 (all of which are described here; the files themselves are gone — see
*Incidents*). Everything below was measured on the delivered bytes, not on a working .blend.

## The file

| field | value |
|---|---|
| `evil_guard_final.glb` | 18 428 208 bytes, md5 `0f1748988de2ea5205346b90a8528324`, FNV-1a32 `0xb4d068f1` |
| build record | inside the GLB: `asset.extras.build` → `rev: 12`, `built: 2027-01-01 14:53 UTC` |
| meshes | `EvilGuard` (102 181 verts / 175 540 tris), `EvilGuard_Axe` (2 770 verts / 5 402 tris) |
| armature | 44 joints, one skin; the axe is 100 % `hand.R` |
| clips | `Idle` 60 f, `Walk` 48 f, `Wave` 60 f, `Slash` 48 f @ 24 fps |
| also shipped | `evil_guard_rigged.blend`, `grounding_audit.json` (same Drive folder), `preview/` |

## Verified numbers

| claim | number | how |
|---|---|---|
| skinning matches Blender | worst **0.000001 m** over reference frames × 4 clips | `scripts/axe_dump.py`, `scripts/axe_glue.py` |
| nothing of the weapon under the floor | min across 216 frames: Idle **0.2095 m**, Walk 0.1746, Wave 0.1912, Slash **0.0019** | per-frame sweep of the export |
| feet | worst **−0.583 cm** (Slash f15); Idle −0.039, Walk −0.255, Wave −0.060 | user's `animation_vision.py`, every frame, `--ground 0` |
| wrist bend | **29.4°** (was 126.6°) | `scripts/carry_pose2.py` |
| shaft vs forearm-axis alignment | **8.9°**, signed | idem |
| axe length | **1.965 m** (0.980 below the fist, 0.985 above) | `scripts/axe_design.py` constants, confirmed in the export |
| grip diameter | 34.8 mm at the fist | `shaft_r_at_z` |
| preview tests | **60 passed, 0 failed** | `node preview/tap_test.mjs` (run against the served bytes) |

## Known defects at this revision

1. **The grip still reads as hooked, not wrapped.** Root cause is source geometry: the Meshy
   hand is an open gauntlet too small to close around a 34.8 mm shaft (0 vertices enclose a
   bore at any radius 9–21 mm). Curl magnitudes 82/64 → 55/40 → 45/30 all look similar at
   30 cm; the crumple is the plate armour, not the rotation.
2. **The axe head is not yet ultra-realistic up close** — the blade reads as a flat pale fan
   from the front and the beak is stubby. Deferred by the user's own priority order.
3. **The butt shoe floats ~21 cm above the floor at rest.** 15 cm more haft (the reference's
   rake) drove the shoe 14.1 cm *under* the floor during the Slash. A rigidly bound weapon plus
   the delivered animations cannot do both; the reference pose and the floor constraint conflict.
4. **Thumb-side orientation is a trade, not a win.** Every wrist-straight solution with the
   spike up puts the thumb side down; `thumb_up` is measured, never optimised.
5. Clip buttons on the phone are **still unconfirmed** — see D3 in `REQUIREMENTS.md`.

## Incidents worth recording

- **A commit vanished from this branch.** `4122df7` ("Ship the corrected carry pose and haft")
  was reported by `git commit` in an earlier turn and is not in the history now; the reflog has
  no trace of it either. `git log --diff-filter=D` proves the files it should have added
  (`REQUIREMENTS.md`, `PLAN.md`, `ROADMAP.md`, `AXE.md`) were **never committed**. Consequence:
  the rev-4…rev-11 GLBs are unrecoverable, so an honest before/after against them is impossible.
  The bytes that matter (`b3655ff`, `aa41957`, rev 12) are intact.
- **Why the sandbox loses files:** `/home/user/work` is outside the snapshot root
  (`/home/user/3d-Human`), so anything only stored there can disappear between turns. `docs/`
  did exactly that. Mitigation now in force: the pipeline scripts, renders, preview and these
  docs all live in the repo.
- **The repo copy of the preview was serving a pre-axe model.** `evil_guard/preview/model/
  evil_guard.glb` was md5 `21fa1d2d…` (10:15, one mesh, **no axe at all**) while the live server
  on :8000 had the current file, and the repo copy also had no `vendor/` so its import map
  pointed at missing modules. Anyone opening the preview from the repo saw a guard with no
  weapon and could reasonably conclude nothing had been done. Both fixed in this commit: the
  repo preview now carries rev-12 bytes and its own `vendor/`.
- **No cache headers.** `python -m http.server` sends none, so a browser may reuse a cached
  `index.html` — and the model URL (`?v=NN`) lives inside that html, so a stale page pins a
  stale model. `preview/serve.py` now answers every request with `no-store`, and the page
  fetches the GLB with `cache: 'no-store'` anyway.
