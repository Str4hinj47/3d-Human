# EMBERFALL Goes Open World — GitHub Research & What Shipped

Research date: 2026-12-24. All candidates checked on GitHub for license,
Godot version support and integration cost in this repo's workflow
(headless CI builds, code-built world, single `main.tscn`).

## Terrain systems

| Repo | ★ | License | Stack | Verdict |
|---|---|---|---|---|
| [TokisanGames/Terrain3D](https://github.com/TokisanGames/Terrain3D) | 5.5k | MIT | C++ GDExtension, v1.1.0-stable | **Best-in-class, not adopted (yet).** Needs per-platform binaries (43 MB release zip) and editor-authored terrain data (heightmap import generates `.res`). Our world is generated in code at runtime, so the data pipeline doesn't fit headless CI without a tooling project. This is the recommended upgrade path — see below. |
| [Zylann/godot_heightmap_plugin](https://github.com/Zylann/godot_heightmap_plugin) (HTerrain) | 2.3k | MIT | GDScript | Same authoring caveat as Terrain3D; lighter (pure GDScript). Good second choice for an editor-driven workflow. |
| [mohsenph69/Godot-MTerrain-plugin](https://github.com/mohsenph69/Godot-MTerrain-plugin) | 1.0k | MIT | C++ GDExtension | Similar niche; smaller community than Terrain3D. |
| [vilmt/Clipmap3D](https://github.com/vilmt/Clipmap3D) | 83 | MIT | GDScript/native | Infinite procedural terrain, but targets Godot **4.6+**; we ship 4.5. Skipped. |
| [PGComai/Infinite-Heightmap-Terrain](https://github.com/PGComai/Infinite-Heightmap-Terrain) | 19 | MIT | GDScript, chunked | Minecraft-style chunk loading is more machinery than a 1.2 km world needs. Skipped. |
| [DigitallyTailored/Godot-Open-World-Database](https://github.com/DigitallyTailored/Godot-Open-World-Database) | 421 | MIT | GDScript streaming | Useful past ~2 km². Not needed yet; noted for expansion. |

**Adopted approach instead:** a code-built heightfield (`scripts/world.gd`)
driven by a pre-generated float heightmap (`tools/prepare_world.py` →
`assets/world/heightmap.bin` + `layout.json`), which feeds the visual mesh,
a `HeightMapShape3D` collider, prop placement and enemy spawning from one
source of truth — so CI is deterministic and the Windows exe needs no
editor-authored data. The generated heightmap is also importable into
Terrain3D later (16-bit PNG/EXR per their heightmap docs).

## Grass & scattering

| Repo | ★ | License | Verdict |
|---|---|---|---|
| [IcterusGames/SimpleGrassTextured](https://github.com/IcterusGames/SimpleGrassTextured) | 594 | MIT | **Technique adopted.** Wind waves + height bend + root/tip gradient on MultiMesh cards (`assets/world/grass.gdshader`, own implementation, credited in-file). |
| [2Retr0/GodotGrass](https://github.com/2Retr0/GodotGrass) | 721 | MIT | Per-blade Ghost-of-Tsushima grass; reference for clumping/wind noise. Heavier integration (global uniforms + noise textures); not vendored. |
| [dip000/godot-landscaper](https://github.com/dip000/godot-landscaper) | 76 | MIT | Grass scatterer + terrain texturer/colorer all-in-one; interesting, immature. Reference only. |
| ProtonScatter (ProtonLabs) | — | MIT | Standard scatter tool for Terrain3D/HTerrain workflows; our scatter is 40 lines of rejection sampling, so not needed. |

## Sky & atmosphere

| Repo | ★ | License | Verdict |
|---|---|---|---|
| [gdquest-demos/godot-4-stylized-sky](https://github.com/gdquest-demos/godot-4-stylized-sky) | 315 | Shader/code **MIT** (art CC-BY-NC-SA) | **Vendored but bypassed:** `stylized_sky.gdshader` copied to `assets/world/` (license in `GDQUEST_SKY_LICENSE.txt`), but it fails to compile on Godot's GLES3 (Compatibility) backend — its helper functions use `TIME`, which the GLES3 sky translator does not provide, and its half-res pass hits a `samplerCube` error. The shipped game therefore uses the built-in `ProceduralSkyMaterial` with matched dusk colors. Shader kept in-repo for a future Forward+ port. |
| [clayjohn/godot-volumetric-cloud-demo](https://github.com/clayjohn/godot-volumetric-cloud-demo) | 369 | MIT | Volumetric cloudscapes demo (2023); heavier than the GDQuest shader. Alternative if denser clouds are wanted. |

## Nature, buildings & textures

| Source | License | Verdict |
|---|---|---|
| Quaternius **Ultimate Stylized Nature** (via [walterpalladino/godot-quaternius-ultimate-stylized-nature](https://github.com/walterpalladino/godot-quaternius-ultimate-stylized-nature), MIT mirror; models CC0 by Quaternius) | CC0 models | **Adopted subset** in `assets/nature/`: birch ×3, pine ×3, maple ×2, oak (`normal_tree`) ×2, dead trees ×3, bushes ×3, rocks ×3 (~970 scattered instances). If the FBX prefabs ever fail to import, `world.gd` falls back to procedural vertex-colour trees. |
| Kenney Nature/Medieval kits | CC0 | No maintained GitHub mirror found (distributed via kenney.nl). Future building-kit source; POIs are code-built meanwhile. |
| [ambientCG](https://github.com/VenitStudios/AmbientCG) mirror | CC0 | The mirror is a Godot *importer addon*, not texture files. Terrain detail textures (grass/dirt/rock/snow albedo+normal, 512² tileable) are generated procedurally by `tools/prepare_world.py` instead — zero provenance risk, tiny repo cost. |

## What shipped (v2 world)

- **1.2 × 1.2 km heightfield** (257² samples, ~4.7 m spacing): rolling
  plains, a ridged mountain ring (peaks ~220 m, snow above ~58 m) doubling as
  the visual horizon, plus a low-res silhouette ring out to 4.2 km.
- **Terrain shader**: triplanar grass/dirt/rock/snow blending by slope,
  height and noise mask, with world-space detail-normal perturbation.
- **9,000 wind-swayed grass cards**, ~970 trees/bushes/rocks (MultiMesh),
  rejection-sampled away from paths, pads and steep slopes.
- **POIs**: Emberfall village (5 huts, well, fences, torches), Ashen Camp I,
  the Ruined Watchtower, and Knight-Captain Vex's castle ruins on a knoll —
  all code-built with StaticBody colliders for major structures.
- **Gameplay**: camps replace waves. Enemies idle at their camp until you
  close to 55 m (or hit them), then engage. HUD objective shows the nearest
  uncleared camp + distance; clearing a camp heals you; clearing all three
  wins. Soft world bound at 555 m (invisible ring colliders + ridged slopes).
- **Sky**: custom sunset shader (`assets/world/sky_dusk.gdshader`) — dusk gradient, sun disc/glow, drifting two-octave clouds, early stars; GLES3-safe (uniform-driven time, no helper-function texture calls). GDQuest shader vendored but bypassed (see table) — warm horizon, sun disc, drifting
  clouds, early stars — with distance fog tuned for vistas (80→1300 m).

## Upgrade path to Terrain3D (when wanted)

1. Download `Terrain3D_v1.1.0-stable.zip` from the GitHub release into
   `addons/terrain_3d/` (binaries for Windows/Linux/macOS included).
2. Export `assets/world/heightmap.bin` as a 16-bit PNG/EXR (values in
   metres; `tools/prepare_world.py` can emit this) and import as a Terrain3D
   region (512 m regions, 1 px = 1 m at 1200² — or downscale to 1024² with
   vertex spacing 1.17). Terrain3D's docs cover HTerrain/Gaea/EXR imports.
3. Paint splat layers from the same four detail sets used by
   `terrain.gdshader`; move scatter into Terrain3D foliage or keep
   `world.gd`'s MultiMesh scatter (heights then sample Terrain3D instead of
   the `.bin`).
4. Enable the plugin in `project.godot`, keep the GDExtension binaries in
   git (they're versioned with the addon), and ship both platform binaries
   in the export.

## Known limits

- Single-LOD heightfield: close-up ground detail relies on the detail
  textures/normals and grass cards (no micro-terrain mesh).
- Trees/rocks are MultiMesh instances. Hero trees near paths/POIs
  have trunk colliders (capped ~220); distant trees/bushes/rocks are
  walk-through by design.
- Mountains are unclimbable past ~45° by design (`floor_max_angle`), backed
  by the invisible bound ring at 555 m.
