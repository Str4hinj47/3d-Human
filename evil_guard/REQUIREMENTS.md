# Acceptance criteria — Evil King's Guard + poleaxe

Written from what the user asked for, in their words. Every "met" below is backed by a number
produced by evaluating the shipped file, and every claim has a render next to it in `renders/`.
Nothing here is marked met because it looked better.

## The weapon ("an ultra realistic giant axe, like this")

| # | requirement | status | evidence |
|---|---|---|---|
| W1 | Poleaxe/halberd form: wide crescent blade with a ground edge, tall needle top spike, rear beak, steel heads bound to a dark wooden shaft by riveted langets, metal butt shoe | **met (shape), partial (close-range steel)** | `renders/grip_v3_sheet.jpg`, `renders/hand_v4.jpg` |
| W2 | ~2 m scale | **met** | 1.965 m total: 0.980 m of haft below the fist, 0.985 m above (`axe_design.py`) |
| W3 | Gripped in the right hand at chest height, shaft raking down past the opposite foot, off-hand empty at the hip | **met at rest, not while moving** | fist world `[-0.315, -0.323, 1.135]`; shaft axis `[-0.333, 0.018, 0.943]`; grip visible in `renders/pose_h2.jpg` |
| W4 | Wood grain runs *along* the haft | **met** | `axe_mat.py` mapping scale `(1.5, 20, 1)`; was `(20, 1.5, 1)`, which fluted it into a curtain pole |
| W5 | Langets actually sit on the wood | **met** | lofted at `shaft_r_at_z(z) + 0.0006` per station; earlier flat straps floated beside the taper |
| W6 | No sword on the belt | **met** | 0 verts beyond r = 0.25 m between h = 0.25 and 0.85 m; re-checked per contact sheet |
| W7 | Right way up | **met, and now self-checking** | per-part heights at Idle f1: spike +1.661…+2.064 m, beak +1.663…+1.773, blade +1.451…+1.716, ferrule +0.210…+0.393. The preview measures this on the loaded skin and shouts `UPSIDE DOWN` if it ever regresses |
| W8 | Blade silhouette: wide crescent, clean edge; beak not stubby; spike base not a flat pale fan | **open** | the user ranked this second; next iteration belongs in `scripts/axe_design.py` |

## The hand

| # | requirement | status | evidence |
|---|---|---|---|
| H1 | Wrist not broken | **met as far as the source rig allows** | wrist deviation **126.6° → 29.4°** (`scripts/carry_pose2.py`, re-solved with 30 000 restarts) |
| H2 | Fingers do not slide off the weapon | **partial** | digits are curled 45°/30° about their own hinge axes and the haft is 34.8 mm at the grip; the *source* gauntlet is an open mitten, so the fingers hook over the shaft rather than enclosing it |
| H3 | Hand not twisted | **met in orientation, open in look** | knuckle ridge faces out, thumb side forward; at 30 cm the plate armour still crumples (`renders/hand_v4.jpg`) |
| H4 | A real enclosed grip bore | **not achievable without new hand geometry** | `scripts/grip_fit2.py --curled --sweep`: **0** vertices inside the bore at every radius from 9 mm to 21 mm. Needs a modelled gauntlet fist (user's `refmodel` option, not yet chosen) |

## Rig and animation (carried over, still binding)

| # | requirement | status | evidence |
|---|---|---|---|
| R1 | Animate the original Meshy source FBX from scratch, not Meshy's own rig | **met** | `scripts/guard_rig.py`, 44 joints |
| R2 | Shoulder joints at the actual armour joint, not the armpit | **met** | sphere fit → `(0.270, 0.025, 1.360)`, pauldron slip 3.60 mm → 0.00 mm |
| R3 | Feet grounded, clean loops | **met** | `animation_vision.py`, every frame of all 4 clips, `--ground 0`: worst −0.583 cm (Slash f15), Idle −0.039, Walk −0.255, Wave −0.060 |
| R4 | Numbers must come from the shipped GLB | **met** | `scripts/rig_eval.py` + `scripts/axe_dump.py` read the export, never the working .blend |
| R5 | Validated with the user's own `blender_vision` tool | **met** | `reports/animation_report.json`, `evil_guard_grounding_audit.json` |
| R6 | Plates rigid, crest upright | **met** | `rigidity_true.json` |

## Delivery and preview

| # | requirement | status | evidence |
|---|---|---|---|
| D1 | Update the three Drive files in place, no new copies | **met** | `update_file` on ids `1EKQI5T…` (glb), `1NLuL3S…` (blend), `1yVktsf…` (audit) |
| D2 | Live preview always on the newest bytes, md5/size/HTTP verified | **met** | rev 12: md5 `0f174898…`, 18 428 208 B, `?v=12`, HTTP 200 |
| D3 | **Animation buttons must respond to taps on the user's phone** | **UNCONFIRMED — the open item** | four rounds of fixes; `mixer.stopAction` (invented API) removed, geometric capture-phase hit-test added, `cache: 'no-store'` fetch added. `preview/tap_test.mjs` proves the wiring headlessly (60 checks) but cannot prove a finger on glass |
| D4 | The viewer must not be able to silently show an old build | **met from rev 12** | the GLB carries its own build record (`scripts/axe_stamp.py` → `asset.extras.build`); the page reads it out of the fetched bytes, checks size + FNV-1a hash, and prints `rev 12 · verified` or a red `STALE COPY` |

## Standing corrections from the user (do not regress)

- "The shoulder skeleton is too low, its in the armpit instead of the shoulder"
- "His fingers are sliding off his hand while idle. And the skeleton is off because of it."
- "His gand is twisted and the axe textire and shape are horrible. Overall you did a pretty bad job"
- "The buttons for animations cant be clicked" ×4 — not closed until the user says so
- Priority order for the current pass: **wrist + grip first, axe head second**
- Reversed by the user: the crown-on-stomach recolour ("Scratch that") — do not resurrect it
