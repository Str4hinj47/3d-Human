# ONE MORE RUN — browser survivor-like for CrazyGames / Poki

> *Survive until dawn. You won't. Try anyway.*

A 10-minute, one-thumb **roguelite survivor game** ("bullet heaven") built with vanilla JavaScript + Canvas 2D — no build step, no external assets, portal-SDK compliant. You only move; your weapons fire themselves. Every level-up is a random 3-way build choice, elites drop chests that explode into upgrades, bosses arrive every 3 minutes, and at **10:00 the sun comes up**. Coins from every run buy permanent upgrades; a Codex tracks undiscovered weapons/passives/evolutions; a seeded **Daily Run** is the same for everyone and shares a spoiler-free result.

## Documents
- [`docs/RESEARCH.md`](docs/RESEARCH.md) — who plays browser games (CrazyGames / Poki audience data), what portals measure, and the psychology of games people can't put down (variable rewards, near-miss, loss aversion, goal-gradient, Zeigarnik, flow, SDT, peak-end), with sources and case studies (Wordle, Vampire Survivors, Suika).
- [`docs/GAME_DESIGN.md`](docs/GAME_DESIGN.md) — the design that research produced: pillars, second-by-second hook schedule, content tables, meta-progression, Daily & sharing, a **psychology → mechanic map**, game-feel spec, screens, architecture, portal compliance checklist, ethical guardrails, KPI targets and roadmap.
- [`docs/ADDICTIVENESS.md`](docs/ADDICTIVENESS.md) — the final engagement pass: research (L4D AI Director, near-miss, endowed progress / goal-gradient, DDA & the 85 % rule, peak-end, dark-pattern regulation), the **Engagement Director** (intensity → pacing cycle, the "most profitable death window", the near-miss generator), the **hook score** (0–100 "addictiveness factor" from player behaviour), every tuning constant and why, verification numbers and the ethics guardrails.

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
  js/audio.js         SFX sampler (122 recorded stems) + synth fallbacks, mix bus, music sequencer/sampler (Web Audio)
  js/input.js         keyboard / mouse / touch joystick
  js/save.js          localStorage save (+ CrazyGames data module sync) + OMR.Engagement (session bookkeeping for the hook score)
  js/director.js      Engagement Director: intensity, pacing cycle, death-window score, near-miss generator, hook score (density-only; see docs/ADDICTIVENESS.md)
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
Every number lives in `game/js/config.js` (XP curve, HP/damage/speed scaling, spawn phases, events, weapon/passive/meta tables, **Engagement Director** `OMR.DIRECTOR`). `node tests/sim.js` validates data references and prints bot-run stats (first kill / first level-up / peak enemies / time of death) so balance changes can be compared; `node tests/engagement.js` verifies the Director (death window, pacing cycle, near-miss odds, hook score) with unit checks and Monte-Carlo bot runs.

## Engagement Director (retention pass)
A hidden pacing system modelled on Left 4 Dead's AI Director: an **intensity** float (damage taken + nearby kills) drives a build → peak → fade → relax cycle that modulates **spawn density only** (never stats, drops or prices; bosses and endless are exempt). A **death-window score** answers "where is it most profitable to kill the player": past the midpoint of the visible goal, ≥ ~65 % of the previous best, a payout that matters vs the next price, in the thick of a fight — when it is open the spawner leans in (+25 %) and a lethal hit may become a once-per-run **"Death's door"** save at 1 HP (~30 % of in-window deaths; Clark 2009 / Kassinove & Schare 2001). The **hook score** (0–100, the "addictiveness factor") is computed from what the player did — restart rate, runs per session, share of deaths in the window, session length, daily streak — and shown as the **Comeback meter** on the results screen. Endowed progress (Nunes & Drèze 2006) gives the next hero's bar a stated "Night-watch bonus" instead of an empty bar; the night track under the timer and the results line switch from "progress made" to "remaining" at the goal midpoint (Koo & Fishbach 2012). Pause → **Pacing** turns it off. Research, formulas, tuning and guardrails: [`docs/ADDICTIVENESS.md`](docs/ADDICTIVENESS.md).

## v0.1 scope (this build)
8 weapons + 8 evolutions, 8 passives, 6 enemy types, elites, 3 bosses + Death (endless), ring/swarm events, **14 heroes across 4 rarities** (Rookie free; Commons/Rares bought with coins; Epics need coins + a milestone; Legendaries earned by feats only — each with its own procedural skin, starting weapon and perks), 10 permanent upgrades, Codex, 14 achievements, Daily Run + streak + share, pause/results/dawn/endless, mobile joystick, synthesized audio/music, portal SDK adapter, save system with migration.

### Per-hero attacks
Every hero's **main attack is its own** (`OMR.ATTACK` in `config.js`): a projectile *skin* (drawn by `Render.drawSkinnedProj`), a *spawn origin* in hero-local px (`OMR.ATTACK_ORIGIN`, mirrored by facing — e.g. the Acolyte's holy orb leaves from the bowl on top of the staff, the Scout's arrows from the bow hand, bombs from the hand), trail/impact colours and a small mechanical *signature* (Scout +12 % speed / +1 pierce, Knight +60 % knock, Gambler +15 % crit, Reaper +1 pierce, Voidwalker +1 chain, Pyromancer burn, Dawnbringer +18 % area, Tinkerer +1 bomb). Aura/Orbit/Lightning heroes get themed rings, orbs and strikes. The evolved starting weapon keeps the hero's skin.

**Melee attacks use a full sword swing performed by the arm** (`Render.armPose` case `"swing"`): anticipation (the hand cocks the blade back over the shoulder as the cooldown runs down) → a fast ~150° cut with a white blade trail and a body lean into the blow → follow-through to forward-down → settle back to guard. Cuts alternate (high diagonal, then a lower flatter sweep) for a combo feel. The slash itself is a tapered **blade trail** at chest height (`Render.bladeTrail`; the hit circle stays on the ground underneath), themed per hero — broad with a gold edge for the Knight, golden with a sun-flare for the Dawnbringer, spectral for the Reaper.

**Every other weapon adapts to the hero too** (`OMR.HERO_STYLE`): each hero has a fighting style — `staff` (Acolyte, Tempest, Sun Priest, Voidwalker), `bow` (Scout), `blade` (Rookie, Knight, Reaper, Dawnbringer), `hand` (Pyromancer, Warden, Gambler, Tinkerer) or `body` (Slime King). Any weapon picked up leaves from that focal point (the staff bowl, the bow hand, the sword hand…), is drawn in the hero's shape language and palette, and gets a hero-specific name in cards / build bar / results (`OMR.WEAPON_NOUNS`, codex keeps generic names). A wizard's Sword is a **Holy Crescent** cast from his staff, his Arrows are **Holy Darts**, his Bomb a **Holy Flask**; the Knight's Bolt is a **Sword Beam**, the Gambler's Arrows are **Flying Cards**, her Slash a **Card Fan**, the Slime King's Knives are **Goo Blades**, and so on for all 14 × 8 combinations (`Render.drawGenericProj`, skins `g_<kind>`; aura/orbit/lightning take the palette + the hero's ornament, `Render.motifDeco`). Evolutions keep their mechanics and take the hero palette with an adjective ("Holy Bladesaw").

**Signature powers** (`exclusive` weapons in `OMR.WEAPONS`): the five casters each start with a power nobody else can pick up and no generic weapon resembles — the Acolyte's **Choir** (summons that shoot on their own clock), the Tempest's **Cyclone** (a tornado that walks into the crowd and drags it in), the Sun Priest's **Sunbeam** (a beam from the book that sweeps), the Voidwalker's **Stasis** (a bubble of stopped time) and the Pyromancer's **Flame Jet** (a sustained cone from the ember in his fist). The Warden's **Bulwark** is the sixth and deals no damage at all: enemies crossing its rim are shoved back, and it turns one enemy shot at a time — bent around his body, then half a second before it can turn another (`Game.wardTick` / `wardSteer`, → **Bastion**, which periodically throws everything leaning on it clear) — since it kills nothing he also starts with the Sword as his Shield Bash. The Slime King's **Royal Brood** is the summoner: he spits out loyal crowned slime subjects that hop at enemies and batter them (`Game.broodTick` / `updateMinions`, drawn by `Render.drawMinions`; → **Slime Legion**, whose subjects split in two on a kill). Mechanics live in `Game.fire()` / `Game.updateZones()` / `Game.updateFields()`; the art is each caster's own `HERO_KIT` drawer over the shared `pk*` primitives in `render.js`.

## Sound effects
SFX are **real recordings**, not oscillator blips: `game/audio/` holds 122 loudness-normalised stems (Ogg Vorbis + an MP3 twin for Safari/iOS; a browser downloads only one set, ~1.1 MB, lazily after the first tap — hottest sounds first, 3 at a time). Each stem is high-passed, trimmed at its onset, given mid-range presence where the recording was sub-only, normalised to a per-category loudness (BS.1770 LUFS: big −17 / stinger −19 / impact −21 / weapon −23.5 / UI −23 / pickup −25.5) and peak-limited to −2 dBFS, so every event sits at its intended level without clipping. Sources are open-licensed packs pulled from GitHub (`game/audio/CREDITS.md` has the file-by-file table and the required credit lines): Meta's **Oculus Audio Pack 01** (CC BY 4.0 — recorded punches, kicks, swooshes, whooshes, metal impacts, sword clashes, bone cracks, squish, magic spells, orchestral level-up/victory/loss stingers, creature roars, coins, locks, drawers, power-ups), artisticdude's **RPG Sound Pack** and Ogrebane's **Battle Sound Effects** from OpenGameArt (CC0 — real sword swings, unsheathing, chainmail, a bow release, slime squelches, potion bubbles, coins), **rubberduck**'s CC0 packs (fire bursts, explosion, cannon, thunder, gems, books, locks) and Kenney's CC0 packs (knife slices, dice, cards, chips, laser zaps, explosions, UI clicks). 

`js/audio.js` maps game events → sample pools (`SAMPLES`) with random variants, small ±pitch jitter, per-sound throttling and a priority voice cap (ambient/pickup sounds are dropped first at 14 voices, regular sounds at 20, stingers always play). The mix bus is: voices → SFX compressor (glue) → master → soft clipper (the only thing that can reach full scale), with a short dark room reverb on the SFX send so the foley sits in one space; big moments (boss, explosion, level-up, death) duck the music for 1.4 s, pause/level-up menus dip and muffle it (−10 dB, low-passed) while open, and death/dawn fade the score out under the stinger. Sword swings play recorded *swings*, kills are heavy punches/kicks (slime-type enemies squish, skeletons crack bones), hits on skeletons ring metal, the bow is a recorded bow release, firebombs add a flame burst under the explosion, equipping a hero unsheathes steel with an armor rustle, chests click open, hearts are potion bubbles, the boss arrives with a creature roar under creeping strings and dies with a blast, a bell and a dying roar, and level-up / dawn / death use orchestral stingers. The original **synthesized** sounds remain as fallback (until decoded, if a file fails) and as a low body under big impacts; the heartbeat and music are procedural. **Music** is an original 8-bar D-minor score (Dm · Bb · F · C · Dm · Gm · Bb · A) at 112 BPM, played by a sampler/sequencer: drums, a Karplus–Strong lute and a filtered saw bass are rendered once into buffers, pads (detuned saws through a breathing low-pass) and the lead (triangle+saw with vibrato and portamento) are live oscillators, all through a hall reverb and a dotted-eighth delay, humanised (±6 ms, ±8 % velocity). Three intensity levels — *night watch* (kick, rim, bass, lute motifs), *battle* (full kit, driving bass, arpeggio, lead on alternate phrases), *boss* (16th hats, toms, 16th arpeggio, lead always on) — switch at bar lines with a crash on the way up, follow the run clock and jump to 3 when a boss/elite is alive or HP is low; denser levels are trimmed so they add density, not just volume. Music level is calibrated offline (≈ −24.5 LUFS at battle intensity) to sit under the SFX.

## Heroes act their attacks (articulated rig)
Every hero is a jointed figure (`Render.drawHero` → `heroPose`): hips, torso, head, two 2-bone IK arms (`Render.ik`) and two IK legs, drawn back-to-front with shading, folds, rim light and outlined gear. Each hand runs its **own motion clock** (`Game.hands.main/off`: seconds since that hand's weapon fired, seconds until it can fire again), so what you see is anticipation → release/strike → follow-through → recovery, driven by the weapon's real cooldown, never a canned loop.

`OMR.KIT` (in `js/config.js`) says, per hero and per weapon kind, **what the hero holds** (`item`) and **how the arm moves** (`anim`) and in **which hand**. Motions (`Render.armPose`): `throw` (cock back → lob → hand dips to the belt pouch → the next bomb appears → raise), `swing` (blade: cock over the shoulder → 150° cut with a white trail → settle to guard, alternating cuts), `whip` (flaming leash: raise → lash forward, the crack travels down the braid with a tip flash → falls back with a wobble), `draw` (bow held out, string pulled during the reload, snap on release, nocked arrow visible), `cast` (staff/book/wand lifts as the cooldown runs down, thrusts with a flash at the focus), `bash` (shield in guard, pushed forward), `fling`/`toss` (cards, daggers, dice flicked from the ear, another ready right after), `skyward` (the free hand rises, a spark jumps from the palm). Projectiles leave from the hand at the release frame (`Render.releasePoint` via `Game.attackOrigin`); staves/books/bows keep their focal points (the bolt leaves the staff bowl).

**The swing goes where the damage goes.** Directional weapons (`OMR.DIRECTIONAL`: slash, bolt, arrows, knives, bomb) turn the hero toward the target they are actually attacking — bombs toward the enemy they will be lobbed at, not just the nearest one — and hold that facing for a moment (`Game.faceHold`), so movement does not yank the body away mid-swing. Each hand remembers its aim angle (`Game.hands.*.aim`); the renderer uses its vertical part (`tilt = sin(aim)`, mirror-invariant) so the cut ends with the blade pointing forward-up for a target above, sweeps low for one below, the whip leash lashes up/down the same way, the bow tilts, thrown items leave the fist toward the target (`Render.releasePoint(item, anim, hand, aim)`), and casters thrust their focus toward it. Auras, orbits (the Tempest twirls the staff as the orbs come round) and sky-lightning are not directional.

The **off hand** carries the first owned weapon whose kit says so (`Game.offWeapon`, priority `OMR.OFF_PRIORITY`): the Pyromancer holds a **Flaming Whip** once Sword is picked up and lashes it while lobbing bombs; the Gambler flings cards, the Warden hurls rocks, the Acolyte throws a flask, the Reaper/Tinkerer lob bombs, Knights/Dawnbringer throw javelins, casters swing their staves. The picked-up weapon keeps the hero's palette, name and attack skin (see `OMR.WEAPON_NOUNS`).

## Ambient grade (living background)
The backdrop is graded along the run and never snaps (`Render.updateGrade`, keys in `Render.GRADE_KEYS`): moonlit navy → deep violet at the first boss → cold small hours → indigo pre-dawn → warm rose/gold at dawn → morning in endless. Ground tint, horizon wash, light colour and vignette strength interpolate between keys by run time and are eased every frame (~0.6 s), boss fights ease in a crimson wash over ~1 s and ease out on kill. On top sit parallax layers — drifting moonlight/dawn pools, fog banks and rising motes — all cell-hashed and time-driven (no per-frame allocation), so the scene breathes even when you stand still. The title screen drifts its gradient slowly (`titleDrift`/`titleGlow`, disabled under `prefers-reduced-motion`).

## Tests
```
node tests/sim.js          # headless balance sim: data checks, hero/save migration, 14-hero sweep, immortal/mortal/meta runs
HERO_SWEEP=1 node tests/sim.js   # 3-run average survival per hero (circle bot)
node tests/engagement.js  # Engagement Director: death window, pacing cycle, near-miss odds, hook score, opt-out + Monte-Carlo bot runs
node tests/render_smoke.js # draws every hero skin in-run + as a portrait against a strict Canvas2D stub
node tests/ui_smoke.js     # DOM-stub flow test: hero shop buy/equip/claim gating, legendary auto-grant, results nudge
node tests/audio_samples.js # sample manifest ↔ folder (Ogg + MP3 twins), decode-all, routing/variants/layering/throttle/priority voice cap, synth fallback
node tests/music_engine.js # scheduler lookahead/step timing, level switches at bar lines (+crash), instrument buffers, routing, degraded-browser fallbacks, NOTE()
npm install && node tests/dom_flow.js   # real-DOM (jsdom) end-to-end: boot → play → level-ups → chest → pause → death → results (comeback meter, near-miss line, endowed bars, Death's door) → heroes/upgrades/codex → share
npm install && node tests/dom_pixels.js  # real page + real rasterizer (Skia): asserts every portrait and the game canvas actually has painted pixels
npm test                  # all of the above
```
