# 3d-Human

Three things made from the same realistic people, with Blender and Three.js:

- **Hold the Gate** (`index.html`): a rebellion in a grey, muddy, wooded valley. Rob the king's chariots and chests, win over rebels, then storm his castle with them.
- **The loft** (`people.html`): walk around as one of four people, with moves and expressions.
- **Characters** (`characters.html`): every person and knight on a plain backdrop, with every animation to play, slow down and step through.

In the loft, pick one of four people (166,000 to 189,000 triangles each), walk and run around a sunlit loft, play gestures and dances, and change their expression.

## Run it

```sh
npm install
npm run dev      # http://localhost:5173 (the loft: /people.html)
npm run characters   # http://localhost:5174, only the characters and their animations
npm run horse        # http://localhost:5175, only the horse (not part of the game or the build)
npm run king         # http://localhost:5176, only the king's castle and the capital's outer ward
npm run towns        # http://localhost:5177, only the three towns and the capital's outer ward
npm run build    # static site in dist/
```

## Controls: Hold the Gate

| | Keyboard and mouse | Touch |
|---|---|---|
| Walk, run | WASD or arrows, with Shift to run | Left thumb, push further to run |
| Cut | Left click or J, again for the next cut | Attack |
| Heavy blow | Hold and let go | Hold and let go |
| Thrust | T or middle click | |
| Backhand cut | V | |
| Feint a heavy blow into a quick cut | C while winding it up | |
| Block | Right click or K | Shield |
| Parry | Raise the shield just before the cut lands | Same |
| Take up or lay down the shield | G | Shield on/off |
| Heavy armour on or off | H | Armour on/off |
| Guard with the sword alone | Lay the shield down (G), then block: a narrower guard that costs more stamina, a thrust slips past it, and arrows are not stopped at all | |
| Roll, or jump on horseback | Space | Roll / Jump |
| Ride, get off, or whistle for the horse | E | Horse |
| Other rival | Q | |
| Bow or sword | F | Bow / Sword |
| Shoot the bow | Hold left click or J to draw, aim, let go | Hold Shoot, drag to aim, let go |
| Lower the bow without shooting | Right click or K | |
| Weight of what you carry | A shield slows your run, heavy armour slows everything, and shield and heavy armour together leave you no run at all | |

The quiver holds 16 arrows. Walk over spent ones to pick them up; finishing a mission fills it. A dead archer's remaining arrows spill beside him, and can be picked up the same way. The bow also works on horseback, even straight behind.
| Pause | Esc or P | Pause button |

## Controls: the loft

| | Keyboard and mouse | Touch |
|---|---|---|
| Walk | WASD or arrows | Left thumb |
| Run | Hold Shift | Push the left thumb further out |
| Look | Drag | Drag on the right half |
| Zoom | Scroll | Pinch on the right half |
| Moves | 1 to 8, or the Moves menu | Moves menu |

## Where things are

The game:

- `src/knight/main.js`: the game loop, camera, menus
- `src/knight/fighter.js`: moves, damage, blocking; `rival.js`: how rivals think
- `src/knight/steed.js`: the horse's gaits, steering, jump and reins; `rider.js`: the knight in the saddle, getting on and off
- `src/knight/archer.js`: drawing, aiming and carrying the bow; `bow.js`: the bow, arrows, quiver and scabbard; `arrows.js`: their flight and what they hit; `limbs.js`: posing arms and hands
- `src/knight/yard.js`, `look.js`, `heraldry.js`: the castle yard, armour materials, coats of arms
- `src/knight/land.js`: the valley's ground, lake, distant haze and its height at any spot; `plants.js`: trees, rocks, grass, flowers
- `src/knight/post.js`: haze and sunbeams, glow, creases, the puddles' mirror, and what each graphics setting leaves out
- `src/knight/effects.js`, `sound.js`, `controls.js`: sparks and dust, sound, keys and touch
- `public/castle`: the yard with its baked light, armour textures, sounds and `knight.person`
- `public/land`: heights, light, roads, plants and ground textures of the valley
- `public/horse/arabian.steed`: the horse with its saddle, cloth and bridle
- `tools/castle`, `tools/knight`, `tools/land`, `tools/horse`: the builds that make them

The characters page: `src/characters/main.js` (lists, player, light) and `vite.characters.config.js` (its own port).

The loft:

- `src/content.js`: the people, moves and faces in the menus
- `src/person.js`: movement, animation, blinking, lips
- `src/camera.js`, `src/input.js`, `src/room.js`: camera, controls, the loft and its light
- `src/materials.js`: skin, hair, cloth and eye shading; `src/faces.js`: expressions and lip shapes
- `models`: one GLB per person, clips included. Open these in Blender or any glTF viewer
- `public/people`: the same people packed smaller for the app (`.person`), which other viewers cannot open
- `public/room`, `public/fabric`: the loft with its baked light, and scanned cloth
- `tools/room`: the Blender build of the loft
- `tools/people`: the Blender build that makes them

## People

`models/*.glb` and `public/people/*.person` are not in git (see Licenses), so a fresh clone has to build the files. You need Blender 5 and two other repositories:

- [metahuman-to-glb](https://github.com/creategamecharacters/metahuman-to-glb): the four source characters, in `docs/characters/{ada,taro}` and `docs/5.7/characters/{bo,bruce}`
- [rocketbox-threejs](https://github.com/ch-bas/rocketbox-threejs) v0.2.1: the clips. In a clone of it, copy `tools/clips.json` from here to `pipeline/clips.json`, then run `npm install`, `node pipeline/download-anims.mjs` and `node pipeline/build-anims.mjs`

```sh
blender -b -P tools/people/build.py -- bruce <metahuman-to-glb>/docs/5.7/characters/bruce/bruce.glb <rocketbox-threejs>/out/animations/raw/male work/bruce.glb
node tools/people/pack.mjs work/bruce.glb models/bruce.glb public/people/bruce.person
```

Ada uses the `female` clips, the others `male`. `build.py` merges the source skeletons into one, repairs the clothes' joint weights, removes skin hidden under cloth, bakes hair, eye and cloth textures, tints the scalp and transfers the clips. Settings per person are in `tools/people/people.json`. For a new person, add an entry there and in `src/content.js`, plus a picture at `public/people/<id>.jpg`.

## The valley

8 by 8 km, about 1,000 m from the lake to the highest peak. `build.py` raises the mountains, lets rivers and landslides carve them, then lays out the castle hill, lake, roads, clearings (`SITES`) and woods. It takes about 90 seconds and needs Python with numpy, scipy, numba and Pillow.

```sh
python tools/land/build.py work/land public/land          # heights, light, roads, places of all plants
python tools/land/ground.py <Poly Haven assets> public/land   # ground textures, flowers and ferns
node tools/land/trees.mjs <Poly Haven assets> public/land     # trees and rocks
```

The trees are grown with [ez-tree](https://github.com/dgreenheck/ez-tree) (MIT). Rocks and ground textures are from Poly Haven (CC0): `rock_moss_set_02`, `leafy_grass`, `forrest_ground_01`, `rock_boulder_dry`, `rocky_trail`, `snow_02`.

## Knight and castle

`public/castle/knight.person` is not in git either: it has Bruce's head. The rest of the castle is, so you only need the last five commands to change it.

```sh
blender -b -P tools/knight/build.py -- bruce <bruce.glb> <sword clips .blend> <Universal Animation Library .gltf> work/knight.glb
node tools/people/pack.mjs work/knight.glb models/knight.glb public/castle/knight.person
blender -b -P tools/castle/build.py -- <Poly Haven assets> <sky.hdr> work/yard 26
blender -b -P tools/room/light.py -- work/yard work/yard/outside.exr public/castle
node tools/castle/pack.mjs work/yard public/castle
python tools/castle/materials.py <Poly Haven assets> public/castle/armour
python tools/castle/sounds.py <OpenGameArt downloads> public/castle/sound
python tools/castle/archery.py <archery recordings> public/castle/sound
python tools/castle/hooves.py <ari_horse_game .wav files> public/castle/sound
```

The armour is modelled over the body by `tools/knight/armour.py`.

## Loft

The packed loft is in git, so you only need this to change it. Put the Poly Haven assets named in `tools/room/build.py` in one folder, each as `<name>/<files>`, with the sky as `sky.exr`.

```sh
blender -b -P tools/room/build.py -- <assets> work/room 28    # builds and bakes; 0 = picture and model only
blender -b -P tools/room/light.py -- work/room <assets>/sky.exr public/room
node tools/room/pack.mjs work/room public/room
node tools/room/fabric.mjs <assets> public/fabric jogging_melange denim_fabric_04 poly_wool_herringbone cotton_jersey bi_stretch
```

## Licenses

- **Loft, castle and fabrics:** [Poly Haven](https://polyhaven.com), CC0.
- **Sword moves:** "Humanoid Soulslike Animations" from OpenGameArt, CC0, and the Universal Animation Library by Quaternius, CC0.
- **Sounds:** recordings from [OpenGameArt](https://opengameart.org), CC0, those of the bow and quiver included. The horse's hooves, whinny and snort are CC0 Freesound recordings cut by [ari_horse_game](https://github.com/mwtorq/ari_horse_game) (tedluberg, SGAK, MrFizzywig, Luisa_Sanchez, swiftoid, skitchscharff, maciejadach, PMarcy, foxen10, Kubuzz, o_ciz, bruno.auzet), packed by `tools/castle/hooves.py`.
- **Knight:** armour made here; the head is MetaHuman Bruce, so the People note applies.

- **Horse:** [Arabian Horse](https://grab3d.com/models/animals/arabian-horse/) by Grab3D (CC0), the 160,000 triangle still copy from [home-among-the-gumtrees](https://github.com/glitter-commits/home-among-the-gumtrees), in `src/horse/arabian.glb`, for the horse page. The game uses the rigged copy from the same page, cut down to 46,000 triangles; saddle, bridle, loose mane and tail and the eyes made here (`tools/horse/tack.py`, then `tools/horse/pack.mjs`).
- **People:** Epic Games MetaHumans, converted by metahuman-to-glb (that project's code is MIT; its license does not speak for Epic's characters). Epic's [license page](https://www.metahuman.com/license) says MetaHumans can be used with any engine, free under $1 million USD revenue. Whether the model files themselves may be handed out, as a public repository does, is not settled here, so they stay out of git. Read Epic's terms before publishing.
- **Clips:** Microsoft Rocketbox, MIT, Copyright (c) 2020 Microsoft ([notice](public/LICENSE-ROCKETBOX.md)), converted with rocketbox-threejs, MIT ([notice](public/LICENSE-rocketbox-threejs.md)). Keep both notices when you publish.

## The story and the king's castle

Six missions, listed in `src/knight/story.js`: the toll chariot, Godric the Green, the prison cart on its small forest road, the tax house, the drawbridge, and
the storming of the castle with everyone won so far. There are only the king's men and the rebels; one of the king's standard-bearers stands alone in the fields west of the small castle. The
king's men wear full armour and helmets; the rebels are poor farmers in patched clothes with cloth hoods and plain plank shields, and the player starts the same way but with his sword only, no shield — the banner he chooses is
carried by his horse, not worn. Progress is kept in the browser (`localStorage`, key `story`).

Three towns stand in the valley, built the way the charters describe: a wall or palisade with gates to count tolls at, a
market square with a cross, a well, stalls, stocks and a guildhall, a church, narrow burgage plots fronting the streets
with gardens behind, smiths by the gates, and fields, suburbs and the gallows outside. Aldmere on the west road is poor
and palisaded; Stoneford in the south-east is a stone-walled wool town with a tall church; Hightown on the toll road is
fortified about a lord's tower house. The capital keeps its castle and first city wall, and has gained a second enceinte
round the suburbs that grew against it — a grand twin-towered south gate on the king's road, ring streets, a second
market square with its own guildhall and church, granaries inside the side gates, and lanes of houses out through the
gate. All of it is in `src/knight/towns.js`, built from the king's own pictures. The roads (`src/knight/roads.js`) run continuous from the start to the castle and out to every town gate — worn dirt ribbons with wheel ruts, edge stones, milestones and signposts at the junctions, stone paving on the king's own road — and each town keeps its own watch while you are near: watchmen at the gates and on patrol, a halberdier at Stoneford's hall, the king's guards on the capital's avenue, and folk standing and walking in the squares. Stoneford's south street is carried over its wet hollow on a stone-banked causeway that feet follow as well as eyes. The gait of the story is unchanged.

- `src/knight/soldiers.js`: the kinds of guards (`KINDS`), what they see, their beats and alarms, tower archers, rebels
- `src/knight/king.js`: castle and city in the game: walls, floors, gates, moat; `src/knight/towns.js`: the three towns and the capital's outer ward; `src/knight/carts.js`: carts; `src/knight/folk.js`: townspeople
- `tools/king/`: builds the castle in Blender

```
python tools/king/textures.py <asset folder> <work folder>/tex public/king/tex
blender -b -P tools/king/build.py -- <work folder>/tex <work folder> 0     # 1: also renders pictures
node tools/king/pack.mjs <work folder> public/king                          # "-" as the first folder: only the crowd people
```
