# Finding the most realistic 3D humans with real animations

Research summary (December 2026) and the reasoning behind what EMBERFALL ships.

## The shortlist, ranked by realism

### 1. MetaHuman (Epic Games) — the realism ceiling

MetaHuman Creator — fully inside Unreal Engine 5.6+ since 2025 — builds
photorealistic, fully rigged digital humans (strand hair, full facial rig,
body correctives, LODs) from real-world scan data, with performance-capture
facial/body animation via MetaHuman Animator
([metahuman.com](https://www.metahuman.com/),
[UE 5.6 announcement](https://www.unrealengine.com/news/unreal-engine-5-6-is-now-available)).
Comparisons consistently rate it the most realistic option for close-up hero
characters, free under Unreal's revenue threshold
([Meshy comparison, Dec 2026](https://www.meshy.ai/blog/makehuman-alternatives),
[UE5 MetaHuman analysis](https://nastyrodent.com/ue5-metahuman/)).

**Why it is not bundled in EMBERFALL's build:**

- A MetaHuman is *authored inside Unreal Engine on a workstation-class
  Windows/macOS machine*; there is no headless/server asset to download that
  we can legally redistribute from this repo.
- Outside Unreal it needs a bridge: **GoDNA** (free Lite tier; one-click
  UE5.6+ exporter on Fab, retargets to a 103-bone Godot humanoid skeleton,
  ARKit face shapes) or MetaHuman Bridge ($9.99+)
  ([GoDNA Lite, Godot Asset Store](https://store.godotengine.org/asset/danikakes/godna-lite/),
  [GoDNA](https://danikakes.itch.io/godna),
  [MetaHuman Bridge for Godot](https://fiftyy.itch.io/metahuman-bridge-for-godot)).
  Since UE 5.6 MetaHumans may be used in *any* engine under the EULA, so this
  route is legitimate — it just requires you to author/export the character
  once on your own machine (steps below).
- LOD0 MetaHumans are expensive (strand hair, correctives); a game needs the
  LOD discipline described in the analysis above.

### 2. Character Creator 5 (Reallusion) — best non-Epic realism

$299 perpetual, Windows-only. HD facial profiles (up to 52 ARKit shapes,
MetaHuman-compatible profile), AccuRIG auto-rigging, FBX/OBJ/USD export with
morphs intact for Blender/Unity/Unreal/Godot
([Meshy comparison](https://www.meshy.ai/blog/makehuman-alternatives)).
Excellent ceiling, but paid, and its content can't be redistributed from here.

### 3. Daz Genesis 9 — free app, licensing homework

Daz Studio is free; figures are fully rigged with FACS face morphs and
thousands of outfits. The catch for games: store content needs an
**Interactive License** for game use, and not every product offers one.

### 4. Ara 3D Gen / MakeHuman (CC0) — best fully-free generator

Open-source, MIT/CC0: 900+ morph targets, photo-based skins, up to ~120k
triangles, auto-rigging with a Mixamo-compatible skeleton, and 70
motion-captured clips from the CMU Graphics Lab database — exportable to
GLB/FBX for any engine ([github.com/olatunde85/3d-gen](https://github.com/olatunde85/3d-gen),
fork: [kuzivakwashetembo8/3d-gen](https://github.com/kuzivakwashetembo8/3d-gen)).
This is the strongest *generator* route if you want to author your own
photoreal-leaning humans for free. Its clips are CMU mocap (real capture,
free for commercial use, not resalable standalone).

### 5. What EMBERFALL actually ships: Quaternius Universal Base Characters + UAL 1 & 2 (CC0)

The highest-realism human we could **legally bundle, verify and animate today**:

- **Bodies:** Universal Base Characters — anatomically proportioned (1.81 m),
  retopologised (~7.3k verts body + separate face/eye meshes), full PBR sets
  (base colour / normal / roughness), 65-joint humanoid rig with finger bones.
- **Animations:** Universal Animation Library 1+2 — 86 clips total on the
  **identical skeleton** (verified joint-for-joint), including a 3-hit sword
  combo split into hits + recoveries, heavy combo, block, shield dash,
  spell casts, rolls, jumps, hit reactions and deaths
  ([UAL1](https://quaternius.itch.io/universal-animation-library),
  [UAL2](https://quaternius.itch.io/universal-animation-library-2)).
- **Licence:** CC0 1.0 public domain — commercial use, no attribution, no
  per-seat fees, redistribution-safe. (Mixamo, by contrast, is free but its
  game-use terms are widely read as ambiguous, and its clips are older
  captures — see [MoCap Online's guide](https://mocaponline.com/blogs/mocap-news/free-motion-capture-animations-guide).)

Honest limits of the shipped rig: face is texture-driven (no blend-shape
facial rig), hair is card/geo rather than strands, and skin shading is
standard PBR rather than MetaHuman's scan-grade materials. At gameplay
camera distances (3–7 m) with armour, helmets and dusk lighting it reads as
a realistic knight; for close-up dialogue faces, use the upgrade path below.

## Upgrade path: put a real MetaHuman in this exact game

1. On a Windows PC, install **Unreal Engine 5.6+** and create your knight in
   **MetaHuman Creator** (in-editor since 5.6). Dress him with the armour
   colours from your preset.
2. Install the free **GoDNA Human Exporter** from Fab (UE 5.6+) and export
   the MetaHuman for Godot; import with **GoDNA Lite** (Godot 4.5+,
   `addons/godna/`) — you get one humanoid skeleton plus skin/eye/hair/cloth
   materials ([GoDNA Lite](https://store.godotengine.org/asset/danikakes/godna-lite/)).
3. In this project, point `scripts/main.gd::_spawn_player()` /
   `_spawn_enemy()` at the exported scene. GoDNA maps bones to Godot humanoid
   names (Mixamo-style), so update the bone-name strings in
   `scripts/character.gd` gear attachers (`hand_r` → `RightHand`, etc. —
   each attachment is in one small function).
4. Animation: reuse the UAL clips merged in `character.gd` — GoDNA retargets
   Mixamo/UE5-mannequin clips on import, and our merge already rewrites track
   paths to whatever skeleton the visual contains.
5. Export Windows again (preset included). Keep LOD2+ for enemies; disable
   body/neck correctives on crowds for frame-rate, per the usual MetaHuman
   optimisation guidance.

## Licence summary for shipped assets

| Asset | Source | Licence |
|---|---|---|
| Male/female base bodies, eyes, brows | Quaternius Universal Base Characters [Standard] | CC0 1.0 |
| Hairstyles (long, buzzed) | Quaternius Universal Base Characters [Standard] | CC0 1.0 |
| 86 animation clips (UAL1 + UAL2 [Standard]) | Quaternius | CC0 1.0 |
| Castle textures, banner, icon | Generated by `tools/prepare_assets.py` | Project original |
| All sound effects & wind loop | Synthesised by `tools/prepare_assets.py` | Project original |
| Engine | Godot 4.5 | MIT |
