# ONE MORE RUN — browser survivor-like for CrazyGames / Poki

> *Survive until dawn. You won't. Try anyway.*

A 10-minute, one-thumb **roguelite survivor game** ("bullet heaven") built with vanilla JavaScript + Canvas 2D — no build step, no external assets, portal-SDK compliant. You only move; your weapons fire themselves. Every level-up is a random 3-way build choice, elites drop chests that explode into upgrades, bosses arrive every 3 minutes, and at **10:00 the sun comes up**. Coins from every run buy permanent upgrades; a Codex tracks undiscovered weapons/passives/evolutions; a seeded **Daily Run** is the same for everyone and shares a spoiler-free result.

## Documents
- [`docs/RESEARCH.md`](docs/RESEARCH.md) — who plays browser games (CrazyGames / Poki audience data), what portals measure, and the psychology of games people can't put down (variable rewards, near-miss, loss aversion, goal-gradient, Zeigarnik, flow, SDT, peak-end), with sources and case studies (Wordle, Vampire Survivors, Suika).
- [`docs/GAME_DESIGN.md`](docs/GAME_DESIGN.md) — the design that research produced: pillars, second-by-second hook schedule, content tables, meta-progression, Daily & sharing, a **psychology → mechanic map**, game-feel spec, screens, architecture, portal compliance checklist, ethical guardrails, KPI targets and roadmap.

## Run it
```bash
python3 serve.py 8080        # static server for game/ with Cache-Control: no-store
# open http://localhost:8080
```
No install, no bundler. Opening `index.html` via `file://` is not supported (use a server).
Use `serve.py` (or any server that sends `no-store`) rather than `python3 -m http.server`: browsers only
re-validate the HTML on a normal reload, so a heuristically-cached old `ui.js` + new `index.html` would
crash boot on a missing element id. Asset URLs are also versioned (`?v=N` in `index.html`) as a second guard;
bump `v` when shipping a breaking change to the DOM contract.

## Controls
WASD / arrow keys, hold the mouse, or drag anywhere on touch (virtual joystick appears under your finger). `P` pauses. `1`/`2`/`3` pick level-up cards. `Space`/`Enter` = "One more run" on the results screen.

## Project layout
```
game/
  index.html          shell + DOM overlays
  css/style.css       theme, HUD, cards, responsive
  js/config.js        ALL tuning + content (weapons, evolutions, passives, enemies, waves, events, meta, achievements)
  js/rng.js           seeded PRNG for the Daily Run
  js/sdk.js           portal adapter: CrazyGames SDK v3 / Poki SDK v2 / no-op (auto-detected; ?portal= override)
  js/audio.js         100% synthesized SFX + procedural music (Web Audio; zero files)
  js/input.js         keyboard / mouse / touch joystick
  js/save.js          localStorage save (+ CrazyGames data module sync)
  js/game.js          run state, weapons, enemies, spawner, spatial-hash collisions, level-ups, chests, results
  js/render.js        procedural Canvas 2D renderer
  js/icons.js         inline SVG icon set (Lucide paths + 2 custom glyphs) — `OMR.icon("sword")`
  js/ui.js            DOM screens: title, HUD, level-up, chest, pause, results, dawn, upgrades, codex, heroes, share
  js/main.js          boot, fixed-step loop, visibility pause
tests/sim.js          headless Node harness: data-consistency check + bot runs (node tests/sim.js)
```

## UI conventions
- **Icons.** UI chrome (buttons, HUD, tabs, achievements) uses the stroke SVG set in `js/icons.js` (`OMR.icon(key)`, inherits `currentColor` via `.ic`; static buttons declare `data-icon="play"`). **Powerups** (weapons, evolutions, passives, meta upgrades, level-up heal/coins) use **emoji**, stored directly in `config.js` (`icon: "⚔️"`) and rendered by `OMR.icon()` as `<span class="ic-emo">`. Labels and buttons never contain emoji.
- **Minimal copy.** Buttons are one word ("Play", "Resume", "Reroll", "Skip"); screens carry a title and at most one line of context (the results near-miss / next-goal line). No hint paragraphs.
- **One accent.** Gold (`--gold`) is reserved for the primary action, Legendaries and coin/XP rewards; everything else is neutral navy surfaces with 1px borders. Rarity colours live in CSS vars `--r-common/rare/epic/legendary`.
- **Type.** System font stack; 11px uppercase letter-spaced `.label`s for hierarchy; `font-variant-numeric: tabular-nums` on all numbers.
- Layout references consulted: `ricardo-foundry/canvas-vampire-survivors` scene mockups (card = type label + name + level delta + one effect line; results = 4 stat tiles + build row + 2 buttons). Icons: Lucide (`lucide-icons/lucide`, ISC).

## Portals
- Zip the **contents of `game/`** (index.html at the root of the archive).
- The SDK is chosen at runtime from the hosting domain / referrer (`?portal=crazygames|poki|none` overrides). Only one SDK script is ever loaded; without a portal everything is a safe no-op.
- Implemented per portal rules: `loadingStart/Stop`, deduped `gameplayStart/Stop` (first input / pause / menus / death / tab hidden), midgame ads only between runs, rewarded ads opt-in (Revive, ×2 coins) with reward granted only on success, audio muted + input disabled during ads, no Esc binding, no custom fullscreen, no external links, pause on blur, iOS audio unlock, safe-area insets.

## Tuning
Every number lives in `game/js/config.js` (XP curve, HP/damage/speed scaling, spawn phases, events, weapon/passive/meta tables). `node tests/sim.js` validates data references and prints bot-run stats (first kill / first level-up / peak enemies / time of death) so balance changes can be compared.

## v0.1 scope (this build)
8 weapons + 8 evolutions, 8 passives, 6 enemy types, elites, 3 bosses + Death (endless), ring/swarm events, **14 heroes across 4 rarities** (Rookie free; Commons/Rares bought with coins; Epics need coins + a milestone; Legendaries earned by feats only — each with its own procedural skin, starting weapon and perks), 10 permanent upgrades, Codex, 14 achievements, Daily Run + streak + share, pause/results/dawn/endless, mobile joystick, synthesized audio/music, portal SDK adapter, save system with migration.

### Per-hero attacks
Every hero's **main attack is its own** (`OMR.ATTACK` in `config.js`): a projectile *skin* (drawn by `Render.drawSkinnedProj`), a *spawn origin* in hero-local px (`OMR.ATTACK_ORIGIN`, mirrored by facing — e.g. the Acolyte's holy orb leaves from the bowl on top of the staff, the Scout's arrows from the bow hand, bombs from the hand), trail/impact colours and a small mechanical *signature* (Scout +12 % speed / +1 pierce, Knight +60 % knock, Gambler +15 % crit, Reaper +1 pierce, Voidwalker +1 chain, Pyromancer burn, Dawnbringer +18 % area, Tinkerer +1 bomb). Aura/Orbit/Lightning heroes get themed rings, orbs and strikes. The evolved starting weapon keeps the hero's skin.

**Melee attacks use a full sword swing** (`Render.swordSwing`): anticipation (blade winds back over the shoulder, hand rises) → a fast ~140° cut with ghost-blade motion blur and a body lean into the blow → follow-through to forward-down → settle back to guard. Cuts alternate (diagonal, then a lower flatter sweep) for a combo feel. The slash itself is a tapered **blade trail** at chest height (`Render.bladeTrail`; the hit circle stays on the ground underneath), themed per hero — broad with a gold edge for the Knight, golden with a sun-flare for the Dawnbringer, spectral for the Reaper.

**Every other weapon adapts to the hero too** (`OMR.HERO_STYLE`): each hero has a fighting style — `staff` (Acolyte, Tempest, Sun Priest, Voidwalker), `bow` (Scout), `blade` (Rookie, Knight, Reaper, Dawnbringer), `hand` (Pyromancer, Warden, Gambler, Tinkerer) or `body` (Slime King). Any weapon picked up leaves from that focal point (the staff bowl, the bow hand, the sword hand…), is drawn in the hero's shape language and palette, and gets a hero-specific name in cards / build bar / results (`OMR.WEAPON_NOUNS`, codex keeps generic names). A wizard's Sword is a **Holy Crescent** cast from his staff, his Arrows are **Holy Darts**, his Bomb a **Holy Flask**; the Knight's Bolt is a **Sword Beam**, the Gambler's Arrows are **Flying Cards**, her Slash a **Card Fan**, the Slime King's Knives are **Goo Blades**, and so on for all 14 × 8 combinations (`Render.drawGenericProj`, skins `g_<kind>`; aura/orbit/lightning take the palette + the hero's ornament, `Render.motifDeco`). Evolutions keep their mechanics and take the hero palette with an adjective ("Holy Bladesaw").

## Sound effects
SFX are **sample-based** (`game/audio/*.ogg`, 62 files / ~770 KB) using Kenney's **CC0** packs pulled from GitHub — *Impact Sounds* (punch/soft/metal hits, bell), *Sci-Fi Sounds* (lasers, explosions, force field), *Digital Audio* (power-ups, zaps, phasers, alarms), *UI Audio* (clicks/switches), *Casino Audio* (chips, cards, dice), *RPG Audio* (knife slices, coins, chop) and *Jingle Sounds* (stingers). See `game/audio/CREDITS.md` for the file-by-file mapping and license. `js/audio.js` maps game events → sample pools (`SAMPLES`) with random variants, ±pitch jitter, per-sound throttling and a 12-voice polyphony cap; hits pick soft/metal variants by enemy type, the Gambler's strike throws dice and her slash flicks cards. Samples decode in the background after the first gesture (hottest first, 3 at a time) and the original **synthesized** sounds remain as fallback (bow shots, sword whoosh, heartbeat, and everything until decoded / if a browser can't decode Vorbis) and as a layered body under big impacts (hurt, explode, thunder, boss, death). Music stays procedural.

## Ambient grade (living background)
The backdrop is graded along the run and never snaps (`Render.updateGrade`, keys in `Render.GRADE_KEYS`): moonlit navy → deep violet at the first boss → cold small hours → indigo pre-dawn → warm rose/gold at dawn → morning in endless. Ground tint, horizon wash, light colour and vignette strength interpolate between keys by run time and are eased every frame (~0.6 s), boss fights ease in a crimson wash over ~1 s and ease out on kill. On top sit parallax layers — drifting moonlight/dawn pools, fog banks and rising motes — all cell-hashed and time-driven (no per-frame allocation), so the scene breathes even when you stand still. The title screen drifts its gradient slowly (`titleDrift`/`titleGlow`, disabled under `prefers-reduced-motion`).

## Developer mode (test every skin)
Open the game with **`?dev=1`** in the URL (e.g. `index.html?dev=1`, or append it to the preview link). The flag is remembered in the save (`settings.dev`), so a plain refresh keeps it; `?dev=0` turns it off. Nothing in `js/dev.js` runs without it, so portal builds stay clean.

A dashed **Developer** panel appears on the title screen:

- **Unlock all heroes** — all 14 selectable immediately (Rookie → Slime King, legendaries included)
- **+10k coins** · **Max upgrades** · **Reveal codex**
- **All weapons in runs** — every run starts with all 6 weapon slots filled, so you can check how each hero reshapes every weapon
- **God mode** — no damage
- **Reset save** — wipes everything (confirm dialog)

In a run: **F7** level up now · **F8** add a weapon · **F9** god mode. Console: `OMR.Dev.unlockAll() · giveCoins(n) · maxMeta() · revealCodex() · levelUpNow() · addWeapon() · resetSave()`.

## Tests
```
node tests/sim.js          # headless balance sim: data checks, hero/save migration, 14-hero sweep, immortal/mortal/meta runs
HERO_SWEEP=1 node tests/sim.js   # 3-run average survival per hero (circle bot)
node tests/render_smoke.js # draws every hero skin in-run + as a portrait against a strict Canvas2D stub
node tests/ui_smoke.js     # DOM-stub flow test: hero shop buy/equip/claim gating, legendary auto-grant, results nudge
npm install && node tests/dom_flow.js   # real-DOM (jsdom) end-to-end: boot → play → level-ups → chest → pause → death → results → heroes/upgrades/codex → share
npm install && node tests/dom_pixels.js  # real page + real rasterizer (Skia): asserts every portrait and the game canvas actually has painted pixels
npm test                  # all of the above
```
