# EMBERFALL Goes Open World — GitHub Research & What Shipped

Research date: 2026-12-24. All candidates checked on GitHub for license,
Godot version support and integration cost in this repo's workflow
(headless CI builds, code-built world, single `main.tscn`).

## Terrain systems

| Repo | ★ | License | Stack | Verdict |
|---|---|---|---|---|
| [TokisanGames/Terrain3D](https://github.com/TokisanGames/Terrain3D) | 5.5k | MIT | C++ GDExtension, v1.1.0-stable | **Adopted (v1.1.0-stable).** CI fetches the release zip and extracts `addons/terrain_3d/` (per-platform binaries included) before import/export; terrain data is built at runtime from baked height/control maps via `Terrain3DData.import_images` — no editor-authored `.res` files, nothing binary committed. See "Terrain3D adoption" below. |
| [Zylann/godot_heightmap_plugin](https://github.com/Zylann/godot_heightmap_plugin) (HTerrain) | 2.3k | MIT | GDScript | Same authoring caveat as Terrain3D; lighter (pure GDScript). Good second choice for an editor-driven workflow. |
| [mohsenph69/Godot-MTerrain-plugin](https://github.com/mohsenph69/Godot-MTerrain-plugin) | 1.0k | MIT | C++ GDExtension | Similar niche; smaller community than Terrain3D. |
| [vilmt/Clipmap3D](https://github.com/vilmt/Clipmap3D) | 83 | MIT | GDScript/native | Infinite procedural terrain, but targets Godot **4.6+**; we ship 4.5. Skipped. |
| [PGComai/Infinite-Heightmap-Terrain](https://github.com/PGComai/Infinite-Heightmap-Terrain) | 19 | MIT | GDScript, chunked | Minecraft-style chunk loading is more machinery than a 1.2 km world needs. Skipped. |
| [DigitallyTailored/Godot-Open-World-Database](https://github.com/DigitallyTailored/Godot-Open-World-Database) | 421 | MIT | GDScript streaming | Useful past ~2 km². Not needed yet; noted for expansion. |

**Adoption path taken:** Terrain3D's data is built in code at runtime
(`Terrain3DData.import_images`) from height/control maps baked by
`tools/prepare_world.py`, keeping the deterministic, code-built CI
workflow — no editor-authored region files. `World.height_at`
delegates to `Terrain3DData.get_height` once built, so visuals,
collision, prop placement and spawning share one source of truth.
(`heightmap.bin` remains as the pre-Terrain3D fallback sampling path;
`layout.json` POIs/paths are still used.)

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
- **Terrain3D heightfield** (v1.1.0-stable, fetched by CI): 1024² baked
  height + control splat maps imported at runtime (grass/dirt/rock/snow
  layers + baked path trails), LOD mesh and `DYNAMIC_GAME` collision
  (around the camera) generated by Terrain3D. The custom triplanar `terrain.gdshader` now
  only shades the distant silhouette ring.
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

## Terrain3D adoption (done 2026-12-24)

CI downloads the pinned `Terrain3D_v1.1.0-stable.zip`, extracts
`addons/terrain_3d/` (binaries included) before import/export, and
`world.gd` builds the terrain at runtime from baked maps
(`assets/world/heightmap_1024.f32` float32 metres +
`control_1024.rgba` splat weights, generated by
`tools/prepare_world.py`). No editor-authored `.res` data and nothing
binary is committed to git; the addon is re-fetched every CI run
(Windows artifact ships the whole `dist/` folder so the GDExtension
`.dll` sits next to the exe). Terrain3D 1.x fully supports the
Compatibility (GLES3) renderer this project targets.

## Known limits

- Terrain3D vertex spacing is 1.17 m (1024² over 1.2 km): close-up
  detail comes from layered detail textures/normals + grass cards,
  not mesh density. Raise the bake to 2048² if finer ground is wanted.
- Trees/rocks are MultiMesh instances. Hero trees near paths/POIs
  have trunk colliders (capped ~220); distant trees/bushes/rocks are
  walk-through by design.
- Mountains are unclimbable past ~45° by design (`floor_max_angle`), backed
  by the invisible bound ring at 555 m.
