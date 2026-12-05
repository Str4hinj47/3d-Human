# Game Design Document — **ONE MORE RUN** (working title)

> *Survive until dawn. You won't. Try anyway.*

A 10-minute, one-thumb **survivor-like ("bullet heaven")** built for CrazyGames / Poki: instant play, random build choices, permanent upgrades, a collection codex, and a seeded Daily Run with a spoiler-free share. Vanilla JS + Canvas 2D, zero external assets, portal-SDK compliant.

Companion document: `docs/RESEARCH.md` (audience + psychology, sourced). This doc turns that research into mechanics. Section 8 is the explicit **psychology → mechanic map**.

---

## 1. Pitch

You are a tiny hero in a field at night. Monsters pour in from the dark. Your weapons fire themselves — **you only move**. Every few seconds something dies, every thirty seconds you pick one of three random upgrades, every minute an elite drops a chest that explodes into upgrades, every three minutes a boss arrives. At **10:00 the sun comes up**. Almost nobody sees it on their first try.

Each run earns coins for permanent upgrades and reveals new weapons, evolutions and characters in the Codex. Once a day there's a **Daily Run** — same seed for everyone, shareable result, light streak.

**Why this genre for this audience:** action gives the best D1 on portals; the roguelite meta gives puzzle-length sessions; runs of 3–10 minutes fit school/office breaks; WASD or one thumb; reads instantly on a phone; chaotic enough to clip.

---

## 2. Design pillars

1. **Zero friction, instant fun** — one tap to play; first kill < 3 s; first choice < 12 s.
2. **Always something in the next 10 seconds** — XP gem, kill, pop, level-up, chest, boss.
3. **Random rewards, player-chosen** — variable outcomes arrive as meaningful choices.
4. **Every run changes the next** — coins → upgrades → discoveries → new character.
5. **Fair by design** — no energy, no forced ads, no punishing streaks, no guilt copy.

---

## 3. Core loop

```
MOVE → auto-kill → collect XP → LEVEL UP → choose 1 of 3 → stronger → harder waves → elite → CHEST (1/3/5 upgrades) → boss → survive → DAWN (10:00)
                                                 ↘ die → results (near-miss / new best) → coins → ONE MORE RUN (instant)
```

Meta loop (across runs): coins → permanent upgrades → deeper runs → codex/achievements → unlock characters → Daily Run → share → streak.

### Second-by-second hook schedule (first run)

| Time | What happens | Hook |
|---|---|---|
| 0:00 | Tap PLAY → already moving; a ring of 14 slimes already closes in, a second wave at 0:05, the trickle spawns at the screen edge; Sword auto-slashes | zero friction |
| 0:02 | First slimes die, gems fly to you with a ping | reward cadence |
| 0:08–0:12 | **LEVEL UP** — 3 cards | first variable reward + agency |
| 0:14 | Bats join (quiet ring); 0:45 **BAT SWARM** ring event | novelty |
| 1:30 | Elite → **CHEST** | jackpot (slot machine) |
| 3:00 | **Boss: Slime King** | peak moment |
| ~3–4 min | First death → "You survived 3:42 — 1:18 from 5:00" | near-miss → instant restart |
| Post-run | +180 coins → buy 4 upgrades (endowed progress) | next run starts stronger |

---

## 4. Content

### 4.1 Heroes (14 skins / 4 rarities — Rookie is free, the rest are bought with coins or earned by feats)
Every hero has its own procedurally drawn skin (`look` spec: body style, hat, held item, cape/wings/aura/trail — and for the Stormcaller steel `pauldrons`, electrified hair standing on end (`hat: "fizz"`, fizzing a little every few frames), a lightning `emblem` on the chest, a `bladeGlow` fuller with a corona at the sword tip and `sparks` crawling off the hair — each an optional key any hero can take). Hair is a shaped cap (`hairStyle`: `short`, `messy`, `long` with a back mass and wind streamers) with a hairline above the brows, a tuft in front of the ear and a shine; the face takes `brow` (`arch`/`angry`/`flat`/`soft`), `mouth` (`flat`), `eyes` (`dot`/`glow`/`closed`), `beard` (full, braided); props: `quiver`, `bandolier`, `pauldrons` (a main plate with a lower lame, the far plate in shadow), `cape` (a cloak flaring behind the shoulders, trailing when running), `bracer` (leather forearm straps), `wings` (a wing arm with a fan of six feathers), `crownGem`, `shield` (a kite shield strapped to the off arm), `shieldEmblem: "tree"` (the Warden's heater), `tabard`/`cross` (a heraldic surcoat), `guard`/`grip` (sword furniture), `fur` (a fur mantle round the shoulders), `stole` + `sun` (the Sun Priest's bands and chest emblem), `runes` (glowing marks down the Voidwalker's robe), `fireCollar` (flames licking up from the Pyromancer's collar), `tatter` (the Reaper's ragged hem), `skullFace` (a grinning skull in the Reaper's cowl: dark sockets with glowing pupils, a nasal cavity, a seam of teeth), `sleeve`, `belt`, `cowl`, `capeTatter`, `pauldronOne`, `bootStrap`, `headScale`; `tabard: false` drops the armour style's surcoat; `head: "skull"` replaces the face with a flaming skull (`heroSkull`); `hairRoot` gives the fizz its dark roots. The hero draws with a finer 1.5-unit outline than the mobs' 2 (`Render.lw`, set in `drawHero`, read by `fs`). Shading follows one light from the upper-right in three tones (`Render.cel` clips a crisp shadow terminator to any shape, `Render.ao` drops the head's shadow on the shoulders, `limb` draws a shadow capsule and a lit capsule inside each form): the head is a lit sphere (shadow tone, lit sphere, lighter core, specular, cheeks, nose shadow), eyes have an iris gradient, pupil, two catch-lights and both lids, hats carry their dark side and lit edge (great helm back and jaw, wizard cone and brim, horned dome, feathered cap, hair cap). The body kit is layered garments on a shaped silhouette: boots with shaft, cuff, sole and toe light; knee wraps; cuffs and bracers; thumbs round the grip; per style a tunic (V collar with lacing, shoulder seams, leather belt with buckle, patterned hem), robe (front panel with trims, sash with a hanging end, dotted hem, collar, scalloped mantle), armour (lamellar faulds with lacing, two-tone cuirass with a bevel, gorget, tabard, belt) or coat (shirt, lapels, high collar, buttons, belt, pocket flaps, tail). Weapons are built as objects: the sword is a tapered blade with lit and shadow faces split along the fuller, a flared cross-guard, a wrapped grip under the fingers and a gemmed pommel; the bow has recurved limbs with nocks, a wrapped grip and a string that bends with the draw; the staff a two-tone shaft with a wrapped grip, a gilded collar and a claw cradling the orb; the scythe a two-tone blade with a lit outer edge; the wrench a red grooved handle with an open steel jaw. Every form also carries a lit and a shadow edge: limbs, boots (sole, toe light), plates (under-edge), cloth (hems with stitches, collar lacing, belt holes and buckle lights, sash light, cape folds), metal (rivets on the great helm, the horned rim and the kite shield, a specular streak, lit fauld edges, gem and pommel lights), wood grain on the staff, barbs on the feather, hair strands, eyelids, inner ears. Headgear is one silhouette per hero: only the Reaper keeps the pointed hood; the Scout wears a ranger's cap with a swaying feather (`feathercap`), the Knight a flat-topped great helm with a cross-shaped vision slit and breath holes (`greathelm`), the Pyromancer exactly the original hooded red fire-mage with a firebomb in his fist (`hat: "hood"`, `item: "bomb"`, `eyes: "dot"`); the renderer also offers a draped `cowl` continuous with a `capeTatter` cloak, a single oversized `pauldronOne`, `bootStrap`s and `headScale` for any hero that wants them, the Voidwalker a floating crest of void crystals over a third eye (`voidcrest`), the Stormcaller electrified hair standing on end (`fizz`: 24 three-tone spikes, root → shaft → bright tip), the Tinkerer brass goggles with lens glints (`goggles`), the Acolyte a bent wizard cone with stars and a bell on the tip (`wizard`), the Rookie a knotted bandana with two tails streaming behind the head (`bandana`). Every hero has a **starting weapon** and **perks** that apply every run. The HEROES screen is a shop: rarity-coloured cards with an animated portrait, price + coin progress bar, and the requirement + progress for gated heroes. Legendaries cannot be bought — they auto-unlock the moment the feat is met (announced on the results screen).

| Rarity | Hero | Cost / Feat | Start | Perks |
|---|---|---|---|---|
| Common | **Rookie** | free | Sword | balanced — the starter |
| Common | **Scout** | 150 🪙 | Arrows | +10% speed, −10% HP |
| Common | **Acolyte** | 250 🪙 | Choir | −5% cooldown, +5% speed, −15% HP |
| Rare | **Knight** | 500 🪙 | Sword | +15% HP, −5% speed |
| Rare | **Pyromancer** | 600 🪙 | Bomb | +15% area, −10% HP |
| Rare | **Warden** | 700 🪙 | Bulwark + Sword (Shield Bash) | +10% HP, +1 armor, −10% speed |
| Rare | **Stormcaller** | 900 🪙 | Arc Lightning | +10% area, +8% speed — his arcs leap from foe to foe |
| Epic | **Tempest** | 1500 🪙 + reach Lv 20 | Cyclone | +15% speed, +10% area |
| Epic | **Reaper's Apprentice** | 1800 🪙 + 3 bosses | Raise Dead | +20% damage, −20% HP |
| Epic | **Tinkerer** | 1500 🪙 + 10 chests | Bomb | −20% cooldown, −5% HP |
| Epic | **Sun Priest** | 2000 🪙 + 5-day streak | Sunbeam | +20% XP, +10% HP |
| Legendary | **Dawnbringer** | survive until dawn | Sword | +10% dmg/speed/HP, golden trail, wings + aura |
| Legendary | **Voidwalker** | complete the Codex | Stasis | +30% luck, +15% area, −10% HP, void trail |
| Legendary | **Slime King** | 10 bosses (lifetime) | Royal Brood | +30% HP, +1 armor, −10% speed — you *are* the slime |

Progression curve: a typical first week of play (≈300–900 coins/day) buys the Commons quickly, Rars over a few days, Epics after a milestone, and Legendaries are stories ("I finally got Dawn"). Perks are deliberately small (≤20%) so the starter stays viable and skill dominates. Old saves (Knight/Mage/Ranger/Tank) migrate onto the new roster automatically.

### 4.2 Weapons (8 base, max level 8, 6 slots)
| Weapon | Behaviour | Evolution (needs max weapon + paired passive) |
|---|---|---|
| ⚔️ Sword | Arc slash in facing direction | 🌀 **Bladesaw** (Might) — 2 blades orbit you |
| 🔮 Bolt | Homing projectile to nearest | ⚡ **Storm** (Haste) — bolts chain to 3 more |
| 🏹 Arrows | N arrows forward with spread | 🌟 **Golden Arrows** (Luck) — pierce everything, high crit |
| 🟣 Aura | Damage ring, ticks every 0.5 s | ☠️ **Plague** (Vitality) — huge ring that slows |
| 💣 Bomb | Lobs at a random enemy, AoE | ☄️ **Meteor** (Area) — bigger, leaves burning ground |
| 🔪 Knives | Fast projectiles in move direction | 🌪️ **Thousand Cuts** (Speed) — knives in all directions, non-stop |
| 🪐 Orbit | Orbs circling you | 🕳️ **Gravity Well** (Magnet) — orbs pull gems |
| ⚡ Lightning | Strike a random enemy on screen | 🌩️ **Thunderhead** (Growth) — 3 strikes |

**Signature powers** (max level 8; each belongs to one caster and is never offered to anyone else — `exclusive` in `OMR.WEAPONS`). Every one is a mechanic the eight generic weapons don't have, so no two casters play alike:
| Power | Caster | What is mechanically new | Evolution |
|---|---|---|---|
| 🔔 Choir | Acolyte | Persistent summons: 2–4 cantors hover round the staff bowl and each sings a homing bolt on its own clock | 👼 **Seraph** (Vitality) — piercing lances; every cantor kill heals 1 HP |
| 🌬️ Cyclone | Tempest | A tornado *walks* into the crowd, drags enemies into its funnel (bosses resist) and shreds them for ~4.5 s | 🌪️ **Hurricane** (Area) — vast, 7 s, nothing escapes the pull, slows |
| ☀️ Sunbeam | Sun Priest | A beam from the book that *sweeps* across the target and the crowd behind it; stays in the casting hand | 🌠 **Solar Flare** (Growth) — twin beams, wider sweep, sets the ground burning |
| ⏳ Stasis | Voidwalker | A bubble of stopped time on the crowd nearest the hero: enemies inside cannot move or strike (bosses are only slowed) | ⌛ **Event Horizon** (Luck) — wider, longer, bursts when it collapses |
| 🛡️ Bulwark | Warden | Deals **no damage**. A ward around the body: enemies crossing its rim are shoved back (hard at the edge, softer inside; two or three leaning on it at once already halve the push, bosses barely feel it) and the ward turns **one shot at a time** — it is bent around his body, then the ward needs half a second before it can turn another; everything else lands. Because it kills nothing he also starts with the Sword, which he performs as a Shield Bash | 🏰 **Bastion** (Vitality) — wider, harder, and every 3.5 s it throws everything leaning on it (and the shots inside) clear |
| ⚡ Arc Lightning | Stormcaller | **Chain lightning from the blade.** An arc leaps from his sword to the nearest enemy, then to the nearest enemy to that one, and again (3 jumps of 110 px, each jump 20 % weaker); nothing is fired while the screen is empty, and every arc is drawn from the hand that performs the cast — a realistic leader channel (wandering, one hard kink) with branches that fade, white core in a blue/violet halo, flickering at 24 Hz; his other weapons follow the same physics (ball-lightning bolts, charged steel, a static field of rising streamers, a real cloud-to-ground Sky Arc) | 🌩️ **Chain Storm** (Luck) — 4 jumps, no falloff, and the first target forks two short arcs into its neighbours |
| 👑 Royal Brood | Slime King | **Friendly troops.** He spits out loyal slime subjects (a colour no enemy wears, each with a crown) that hop at the nearest enemy and batter it; only `count` live at once, each lives ~9 s, bosses squash them, slams and meteors kill them. The king himself deals nothing — his first picked-up weapon is his only other offence | 🎖️ **Slime Legion** (Growth) — bigger armoured subjects, more of them, and every one that scores a kill splits in two |
| 💀 Raise Dead | Reaper's Apprentice | **The dead rise.** He lifts the scythe and skeleton warriors climb out of the ground round his feet (bone-white, in his ragged purple, rusty swords, his green in their eye sockets) — they *walk* at the nearest enemy and cut it, lunging into the blow with a clang; only `count` stand at once, each lives ~12 s, bosses squash them, slams and meteors kill them. Unlike the King he is no bystander — his +20 % damage rides on everything else he picks up | ⚔️ **Grave Host** (Might) — helmed skeletons with shields, more of them, and every enemy that falls anywhere on the field rises again under his banner (never past the cap) |

### 4.3 Passives (8, max level 5, 6 slots)
Might (+dmg), Haste (−cooldown), Vitality (+max HP), Speed (+move), Area (+size), Magnet (+pickup), Growth (+XP), Luck (+crit, better chest odds).

### 4.4 Enemies
Slime (basic; hops, contact; an evil face — yellow eyes under a V of heavy brows, a wide toothy grin that opens when it lunges) · Bat (fast, wobble; **dive** — locks a direction, dashes 2.1× for 0.42 s, 2.6 s cooldown) · Skeleton (medium; **slash** — 0.28 s wind-up with the sword raised, then a reach-26 arc) · Spitter (ranged; mouth glows as the spit charges, lobs acid globs) · Ghost (fast, translucent, reaches with little arms) · Brute (tank; **slam** — 0.45 s wind-up with both fists raised, then a ground strike + shock ring). **Elites** (gold ring, 12× HP, drop chest). **Death** arrives in Endless after dawn.

**Bosses — one signature pattern each, harder the later it arrives; every attack is telegraphed, so dodging is a skill read, not luck.** All bosses enrage below 50 % HP (banner + shock ring + screen shake: faster cooldowns, more projectiles). Each spawns its own minions. Tunables live in `OMR.BOSSES` (`game/js/config.js`), behaviour in `Game.updateBoss` (`game/js/game.js`), art in `Render.bossSlime/bossBone/bossDoom` (`game/js/render.js`).

| Time | Boss | Pattern | How you dodge it |
|---|---|---|---|
| 3:00 | **Slime King** (the original boss attack, kept) | Chases + touch damage; 4 slimes every 7 s; when kited beyond 160 px, spits a **6-way fan** (0.9 rad, 250 px/s) every 3.2 s | Sidestep the fan between the globs; keep moving so it never corners you |
| 6:00 | **Bone Lord** (caster) | Keeps ~120–280 px: **5-bone volley** every 2.6 s — staff flares for 0.38 s, *then* the bones fly (7 bones, 2.0 s, faster when enraged); if you get inside 150 px, a **12-bone ring** (16 enraged) every 6.5 s; 3 skeletons every 8 s | Keep circling through the wind-up so the volley lands where you *were*; for the ring, walk into a gap |
| 9:00 | **Doom Brute** (bruiser, three attacks that alternate — never the same one twice in a row) | **Charge**: at 150–420 px, a 0.7 s aim line locks (dashed lane + arrow), then a 540 px/s dash (dmg ×1.4); enraged → immediately charges again. **Ground slam**: inside 150 px, 0.65 s circle (r 115, 130 enraged) then eruption + 10 fire sparks when enraged. **Meteor rain**: every 9 s, 4 (6 enraged) staggered fire circles (r 50) — the first lands *on you*, the rest around; 2 brutes every 9 s | Step out of the lane *after* it locks (it can't turn); leave the slam circle before it fills; keep moving so the first meteor misses, then watch the ground |

Ground hazards (`Game.updateHazards`, `Render.drawHazards`): a circle fills as the timer runs down, erupts once (damage if you are inside), then fades — the fill *is* the timer. Boss projectiles have their own art: spinning bones, acid globs with trails, fire.

### 4.5 Difficulty director
- Continuous spawner phases (interval per type tightens every ~60 s), HP ×(1 + 0.25m + 0.02m²), spawn rate ×max(0.35, 1 − 0.07m).
- Ring events (circle of N enemies closing in) at 0:45, 2:00, 4:00, 5:30, 7:30, 9:45.
- Elites at 1:30, 4:30, 7:00 (×2). Bosses at 3:00, 6:00, 9:00.
- Enemy cap 260 (perf), particles 400, damage texts 60.

---

## 5. Meta-progression (between runs)

### 5.1 Coins
`coins = kills×0.25 + level×3 + seconds×0.15 + bossKills×25` → a 4-minute first run ≈ 150–200 coins. Costs: `25 × (level+1)^1.6` → first purchase 25 coins. **You can always buy something after a run.**

### 5.2 Permanent upgrades (10 tracks)
Might, Haste, Vitality, Speed, Area, Magnet, Growth, Luck (5 lvls each), Armor (3), Revival (1). Each shows a progress bar "next level in N coins".

### 5.3 Codex
Weapons / Passives / Evolutions / Characters tabs. Undiscovered = silhouette "???" with a riddle hint ("Evolve a maxed Sword with Might"). Discovered when acquired.

### 5.4 Achievements (toast + coin reward)
First Blood · Century (100 kills in a run) · Slayer (1,000 total) · Level 20 · Level 30 · Survive 3:00 · Survive 5:00 · Survive 10:00 (Dawn) · First Evolution · Boss Slayer · 5 Chests · Collector (10 codex) · Daily ×3. (Heroes are no longer tied to achievements — see 4.1.)

### 5.5 Rerolls
Meta "Luck" also grants 1 reroll per run per 2 levels of Luck (v0.1: 1 reroll/run). Skip gives +10 coins.

---

## 6. Daily Run & sharing

- Seed = UTC date `YYYYMMDD`. Knight + Sword for everyone. Enemy spawns, ring events, level-up option rolls, chest rolls, crits are seeded. Player choices differ → same world, different fates.
- Streak 🔥 increments once per day when a Daily is finished. **Light:** it is a badge, nothing is lost, nothing is sold to protect it.
- Result text (spoiler-free by nature, compact, chat-friendly):

```
One More Run · Daily #204
🕗 7:12  ⬆ Lv 28  💀 1,104
⚔️🔮🟣⚡ ✨ evolved: Storm
🔥 5-day streak
```
- Share via Web Share API → clipboard fallback → toast "Copied!". Also a "Copy result" button on normal runs.

---

## 7. Game feel ("juice") spec

- **Hit:** enemy flash white 60 ms, 2–3 sparks, damage number (small; crits yellow, bigger).
- **Kill:** 6–10 particle burst in enemy colour, pop SFX (pitch varies), squash animation.
- **Gem pickup:** sine ping (throttled), gem accelerates toward player with trail.
- **Level-up:** 0.25 s slow-mo → freeze, chime arpeggio, cards slide in staggered.
- **Chest:** slow-mo 0.15× for 1.2 s, "CHEST!" banner, roll sound → reveal list, coins fly.
- **Boss death:** hit-stop 120 ms at 0.2×, big shake, shockwave ring, `happytime()`.
- **Player hurt:** red vignette flash, shake, low thud; HP < 30% → pulsing vignette + heartbeat.
- **Evolution:** gold flash, screen shake, big text "STORM UNLEASHED", codex toast.
- **Audio:** 100% synthesized (Web Audio): no files to download. Music: minimal procedural loop (bass + arp + hats) that adds layers with intensity; mute toggles for music and SFX separately.
- **Rendering:** Canvas 2D, DPR-aware, camera follow, pattern-tile ground, vignette cached, culling off-screen draws.

---

## 8. Psychology → mechanic map

| Principle (research ref) | Mechanic in this game | Where the player feels it |
|---|---|---|
| Variable-ratio reinforcement (C1) | Random 3-choice level-ups; chests 1/3/5 upgrades; crits; rare drops | "What will I get this time?" |
| Anticipation > reward (C2) | Slow-mo before chest reveal; staggered card entrance; evolution glow | The half-second before the reveal |
| Near-miss (C3) | Death screen gap framing; 3/5/10-minute achievement thresholds; boss at 9:00 | "48 seconds from my best" |
| Loss aversion / streaks (C4) | Daily streak 🔥 (light); best time protected and shown | Wanting to keep the 🔥 going |
| Goal-gradient (C5) | XP bar; 10:00 dawn countdown; upgrade cost bars | Pushing harder near the end |
| Zeigarnik (C6) | Codex silhouettes, evolution riddles, locked characters | "What's behind the ???" |
| Flow (C7) | Scripted escalation; enemy tiers; events | Time disappears |
| SDT autonomy (C8) | Build choices, 4 characters, reroll/skip | "My build" |
| SDT competence (C8) | Numbers go up, power fantasy, personal bests | "I'm getting stronger" |
| SDT relatedness (C8) | Shared Daily, share text, same-seed comparisons | "Did you beat 7:12?" |
| Peak-end (C9) | Death sequence, results card, ONE MORE RUN | The run *ends well* even when you die |
| Compounding (C10) | All of the above in one system | Hard to leave |
| Juice (C11) | Full section 7 | Felt pleasure |
| Shareability (C12) | Spoiler-free result text | Posting it |
| Endowed progress (Nunes & Drèze 2006) | Coins after first run buy 3–4 upgrades; next hero's bar starts at 40 % with a stated "Night-watch bonus" instead of empty | Immediate meta progress |
| Pacing / AI Director (L4D, Booth 2009) | Engagement Director: intensity → build/peak/fade/relax cycle modulating spawn density; bosses exempt | Fights breathe; peaks land harder |
| Death window + near-miss (Clark 2009; Kassinove & Schare 2001) | Deaths are nudged toward "late in a goal, ≥ ⅔ of best, meaningful payout, mid-fight"; 30 % of in-window lethal hits → once-per-run Death's door at 1 HP | "I *almost* had it" → one more run |
| Hook score (portal KPIs) | Comeback meter on results: 0–100 from restarts, runs/session, deaths-in-window, minutes, streak | Seeing the loop work |
| Opt-out (SDT autonomy; dark-pattern literature) | Pause → Pacing toggle (fixed spawn rate, no near-miss) | Trust |
| Fairness (VS lesson) | No energy/forced ads/punishing streaks | Trust → return |

---

Full research, formulas and tuning for the Director: [`ADDICTIVENESS.md`](ADDICTIVENESS.md).

## 9. Screens & flow

```
TITLE ──▶ PLAY ──▶ GAMEPLAY ⇄ LEVEL-UP (3 cards) ⇄ CHEST (auto) ⇄ PAUSE
  │                      │
  ├─ DAILY ──────────────┤
  ├─ UPGRADES            ├─▶ DEATH/RESULTS ──▶ ONE MORE RUN (instant)  [midgame ad here, natural break]
  ├─ CODEX               │                 ├─▶ UPGRADES
  ├─ CHARACTERS          │                 └─▶ MENU
  └─ ⚙ sound/music       └─▶ DAWN (10:00) ──▶ KEEP GOING (Endless) / RESULTS
```
HUD: HP bar (red), XP bar (green, full width), timer (center), level, kills, coins, pause/mute buttons; boss HP bar when a boss is alive; event banners ("BAT SWARM!").

Mobile: virtual joystick appears where you touch; cards stack vertically; all tap targets ≥ 52 px; safe-area insets respected.

---

## 10. Technical architecture

```
game/
  index.html        — shell, SDK loader, DOM overlays' roots
  css/style.css     — theme, screens, HUD, cards, responsive
  js/config.js      — all tuning + content data (weapons, passives, enemies, waves, meta, achievements)
  js/rng.js         — seeded PRNG (mulberry32) for Daily
  js/sdk.js         — portal adapter: CrazyGames v3 / Poki v2 / no-op; dedupe; ads; data save
  js/audio.js       — Web Audio synth SFX + procedural music
  js/input.js       — keyboard, mouse-hold, touch joystick
  js/save.js        — localStorage + SDK data module; defaults; migrations
  js/game.js        — run state, spawner, weapons, collisions (spatial hash), level-ups, chests, results
  js/render.js      — Canvas 2D drawing (enemies, player, weapons, particles, HUD-ish overlays)
  js/ui.js          — DOM screens, cards, toasts, results, share
  js/main.js        — boot, loop (fixed step), resize, visibility pause
```
No build step. No external requests except the portal SDK (dynamically chosen). Works in iframes, `file://` not supported (ES features only), tested over http(s).

---

## 11. Portal compliance checklist (build-time)

- [x] SDK auto-detect (referrer/host/`?portal=`) — only one SDK loads per host; no-op elsewhere.
- [x] `loadingStart/Stop` around boot; `gameplayStart` on first input / run start; `gameplayStop` on pause, level-up, chest, death, dawn, blur; deduped.
- [x] Ads: midgame only between runs (after results → on "One More Run"), ≥ 90 s apart; rewarded opt-in (Revive once/run, ×2 coins at results); mute+pause+input-off during ads; ad-blocker safe (reward only on success).
- [x] No Esc binding; no custom fullscreen; no external links; no other-portal branding.
- [x] Pause on `visibilitychange`/blur; resume via tap.
- [x] iOS audio unlock on first gesture; separate SFX/music toggles persisted.
- [x] `user-select:none`, `touch-action:none`, context menu prevented, safe-area insets.
- [x] Performance: ≤ 260 enemies, pooled particles, spatial hash, DPR cap 2, culling. Target 60 fps on a 4 GB Chromebook.

---

## 12. Ethical guardrails (what we deliberately don't do)

- No energy/lives system, no wait timers, no "streak saver" purchases, no guilt notifications.
- Ads never interrupt gameplay; rewarded ads are opt-in and clearly labelled (video icon, not green).
- Randomness never costs money; there is no shop for outcomes.
- Streaks never remove anything; they are achievements, not contracts.
- Session length is bounded by design (10-minute dawn), with a clear end screen — the game respects "I'm done".
- A visible "I'm done for today" isn't needed because the loop is honest: the fun *is* the hook.

---

## 13. KPI targets (post-launch on portals)

| KPI | Platform avg | Target |
|---|---|---|
| Click → play | 65% | 75%+ (one-tap title) |
| Playing at 1 min | 80% | 90%+ (first level-up ≤ 12 s) |
| Avg playtime | 10 min | 14+ min (2–3 runs/session) |
| D1 | 6.7% | 12–15% (Daily + meta + codex) |
| D7 | ~3% | 6%+ (characters/evolutions/codex) |
| Runs per session | — | 2.5+ |

Instrumentation via SDK events + local counters (runs, best time, upgrades bought) — no third-party analytics.

---

## 14. Roadmap

**v0.1 — Vertical slice (this build):** full core loop, 8 weapons + 8 evolutions, 8 passives, 6 enemies, elites, 3 bosses, events, 4 characters (3 locked), coins + 10 upgrades, codex, achievements, Daily Run + share, pause/results/dawn/endless, mobile joystick, synthesized audio, SDK adapter with no-op fallback, save system.

**v0.2 — Feel & balance:** playtest tuning (first-run death ≈ 3–4 min; Dawn reachable with meta by run ~8–12), damage-number readability pass, music intensity layers, second background biome, DPS recap on results, "build" share icons.

**v0.3 — Portal submission:** Poki + CrazyGames SDK verified in their preview tools, loading screen timing, ad placements validated, asset budget check (<1 MB total), localization strings table (EN first), QA on iOS Safari / Android Chrome / low-end Chromebook.

**v1.0 — Post-launch:** weekly "Mutation" modifier on Daily (e.g., "all enemies fast, +50% XP"), seasonal cosmetics (no gameplay power), leaderboards if portals provide them, second map.

---

## 15. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Crowded genre on portals | Differentiate via Daily + codex + fairness + feel; strong thumbnail; name that states the hook |
| Name collision ("One More Run") | Check trademark before submission; alternates: *Till Dawn*, *Horde Till Dawn*, *Dawnbreaker* |
| Mobile perf with 200+ enemies | Spatial hash, pooled particles, DPR cap, culling, quality tier that lowers caps on low FPS |
| First run too hard/easy | All numbers in `config.js`; tuning targets written above; simulate via telemetry after launch |
| Portal rejection | Compliance checklist above; test both SDKs in their dev previews; no external requests |
| Ad fatigue | Midgame only between runs, platform-controlled frequency; never mid-run |
