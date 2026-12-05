# Research Brief — Browser-Game Portals & the Psychology of "Can't-Stop" Games

Purpose: ground the design of our portal game (working title **One More Run**) in who actually plays on CrazyGames/Poki, what those portals measure, and the behavioural science behind games that people can't put down. Everything below is sourced; links at the bottom.

---

> **Engagement pass:** the retention research behind the shipped Engagement Director (L4D AI Director pacing, near-miss, endowed progress / goal-gradient, DDA & the 85 % rule, peak-end, the "continue" fail moment, dark-pattern regulation) plus the model, tuning and verification lives in [`ADDICTIVENESS.md`](ADDICTIVENESS.md).

## 1. Executive summary (TL;DR)

1. **The audience is enormous and bored-in-short-bursts.** Poki reports 100M+ monthly players; CrazyGames 50–60M+ and 3B+ gameplays/year. 37% of web gamers play *multiple times per day*, 86% weekly or more. Sessions on CrazyGames average ~30 min, split across 2–3 titles.
2. **They are not "poor" players — they are *constrained* players.** 71% of web gamers also own consoles or gaming PCs. They play in the gaps: school Chromebooks, office PCs, commutes, bathroom, lunch break. HTML5 is invisible to school/office firewalls (the "unblocked games" phenomenon), which is a silent growth engine.
3. **Core demographic is 12–25 on CrazyGames** (teens → competitive .io; older → puzzle), broader and more casual on Poki. Mobile is the majority of traffic globally (Asia-Pacific alone ≈47% of HTML5 players).
4. **What portals reward:** click-to-play conversion (Poki: 65%+), % of players still playing after 1 min (CrazyGames: 80%+ is "good"), playtime (10+ min is "success"), and **D1 retention 10–15% vs a ~6.7% platform average**. Hypercasual and puzzle own the browser; action has the best D1, puzzle the longest sessions.
5. **The science of "sticky":** variable-ratio rewards (Skinner), near-miss (Clark et al.), loss aversion / streaks (Kahneman & Tversky), goal-gradient (Hull), Zeigarnik (unfinished collections), flow (Csikszentmihalyi), self-determination theory (autonomy/competence/relatedness), dopamine *anticipation* > reward (Berridge), and the peak-end rule. **Stacking several of these compounds the pull** (Media Psychology, 2026).
6. **Wordle's lesson:** one shared challenge per day + spoiler-free shareable result + zero friction + calibrated difficulty + a *light* streak. The share format *was* the marketing.
7. **Vampire Survivors' lesson:** one verb (move), first meaningful choice in <60 s, a reward every few seconds, random 3-choice level-ups (variable reward *with* agency), visible power fantasy, and a meta-layer that makes every run unlock something. Pure "just one more run".
8. **Suika's lesson:** visual clarity that streams well, honest near-misses, emergent chain reactions that become clips, cute-but-not-childish art.
9. **Portal technical must-haves:** works in an iframe, mobile + desktop, instant load, pause on blur, mute button, no external links or other-portal branding, correct SDK events (`gameplayStart/Stop` dedupe, ads at natural breaks only, audio muted during ads), iOS audio unlock, no Esc binding (CrazyGames), no custom fullscreen button.
10. **Conclusion:** the strongest "unskippable" design for this audience is a **short-run survivor-like ("bullet heaven") with random build choices, meta-progression, a collection codex, and a seeded Daily Run with a spoiler-free share** — wrapped in instant play, heavy game-feel, and portal-compliant SDK integration.

---

## Part A — Who plays browser games, when, where and why

### A1. Platform scale & shape

| | **Poki** | **CrazyGames** |
|---|---|---|
| Monthly players | 100M+ (2026), 10× since 2020 | 35M (2024) → 40M+ (2025) → "50M+" in own FAQ → 60M+ (Oct 2026 press) |
| Gameplays | hundreds of millions / month | 300M / month (2024) → 3B / year (2026) |
| Catalogue | curated, ~1,500–1,900 live titles | 4,000+ titles, open submissions + curation |
| Core audience | broad casual; strong mobile share; puzzles, dress-up, casual action, kids→adults | 12–25 core; teens → .io/competitive, older → puzzle; US/UK/AU strong, India/Turkey growing |
| Session | 11–20 min typical, >25% over 30 min | ~30 min average per game session |
| Tech | HTML5 only; web-exclusive deals common | HTML5 + Unity WebGL; companion app |

Sources: [Poki via CB Insights](https://www.cbinsights.com/company/poki), [Super League white paper summary](https://www.stocktitan.net/news/SLE/new-super-league-white-paper-sizes-up-the-web-s-most-overlooked-ad-foyzxlbip2g8.html), [Poki vs CrazyGames 2026 comparison](https://tech-insider.org/ie/free-games-online-poki-vs-crazygames-vs-itch-io-2026/), [CrazyGames FAQ](https://docs.crazygames.com/faq/), [GamesBeat: CrazyGames 35M](https://gamesbeat.com/crazygames-hits-35m-users-for-browser-games-and-launches-social-multiplayer-features/), [CrazyGames marketing interview](https://pathmonk.com/web-gaming-marketing-insights-rafael-morgan-from-crazy-games/).

### A2. Habit intensity (Poki / Atomik Research; New Super League 2026)
- **86%** of web gamers play weekly or more; **37%** play multiple times per day.
- Sessions: >25% exceed 30 min; only ~4% end under 5 min.
- **71%** also own consoles/gaming rigs — Poki's COO: *"A huge portion of web players also own premium hardware, playing web titles during commutes and breaks in between AAA gaming sessions… instant, zero-friction play appeals as much to hardcore gamers as to players feeling priced out."*
- 27% report spending $50+/month on such experiences (monetizable audience exists, but portals monetize via ads first).

### A3. Who, when, why — synthesis

**Who**
- Teens (12–18) on school Chromebooks/laptops; young adults (18–30) on work PCs and phones; a long tail of older casual puzzle players (CrazyGames gets bug reports from retirees about level 2048).
- CrazyGames skews male/competitive; Poki skews broader/more female/casual. Design for both: cute-but-not-childish art, no gore, no reading required.

**When**
- School hours (breaks, "study hall"), 15:00–18:00 after school, work breaks and commutes, evenings. The 37% multi-session figure means the game must be excellent in **3–10 minute slices** and reward coming back the same day.

**Where**
- Restricted networks: HTML5 looks like any web app to a firewall → the "unblocked games" ecosystem is a massive, invisible distribution channel ([winrogames](https://winrogames.com/blog/guides/why-html5-games-are-more-popular-than-ever)).
- Low-end hardware (4 GB Chromebooks) and phones. Performance budgets matter more than fidelity.
- Phones: Asia-Pacific ≈47% of HTML5 players; mobile-first is non-negotiable.

**Why**
- Kill time / boredom relief with **zero commitment**: no install, no login, no updates, no storage.
- **Instant gratification** — "click → play" in seconds; lose → restart instantly → try again ([onlinegamespix](https://onlinegamespix.com/blog/no-download-no-waiting-why-browser-games-still-hit-in-2026)).
- Small social rituals: 2-player games on one keyboard, comparing scores with the person next to you.
- Low-stakes escape during the day.

**What they don't have:** patience. Loading and "time to fun" are measured in single-digit seconds. Tutorials are skipped. Controls must be one thumb or WASD.

---

## Part B — What the portals measure (our real KPIs)

From a 2025–26 web-game opportunity study ([html5-game-opportunity-report](https://github.com/pocketagent98-ai/html5-game-opportunity-report)) and GameAnalytics-type benchmarks:

| Metric | Platform average | "Success" | Notes |
|---|---|---|---|
| Click-to-play conversion | — | **65%+** (Poki) | thumbnail + first frame matter |
| % playing after 1 min | — | **80%+** (CrazyGames) | "first minute brilliant" |
| Avg playtime | 5+ min | **10+ min** (CrazyGames) | chaining runs is the lever |
| D1 retention | **≈6.7%** | **10–15%** | web is brutal vs mobile (~22–26%) |
| Session length | 11–20 min (Poki) | >30 min for a quarter of sessions | |

Per-genre web benchmarks (same study): Puzzle 21 min / 6.2% D1 · Word 14 / 7.6% · Action 13 / 8.1% · Hypercasual 8.6 / 6.0% · .io 9 / 5.7%. CrazyGames' 1.74B-session US study: hypercasual #1 for 79% of the year, puzzle 21%.

**Implication:** Action has the best D1; puzzle has the longest sessions. A **roguelite survivor-like** is action-fast (D1) but with deep replay and meta (session length). Mobile hyper-casual benchmarks (D1 25–35%, D7 8–15%, sessions 3–5 min) are the calibration for how short a run must feel.

---

## Part C — The psychology of games people can't stop playing

Each principle: what it is → evidence → how hit games use it → **how we use it**.

### C1. Variable-ratio reinforcement (Skinner)
Reward after an *unpredictable* number of responses produces the highest response rate and the most extinction-resistant behaviour of any schedule; mixing frequent small rewards with rare large ones is strongest. "There is no safe moment to stop." ([teachboston](https://www.teachboston.org/variable-reward-schedules-gambling/))
- *Used by:* slot machines; social feeds; Vampire Survivors' random level-up choices and treasure chests ("a slot machine you always win").
- **Ours:** every level-up rolls 3 random options from your eligible pool; chests from elites roll 1/3/5 upgrades with luck-weighted odds; crits; rare heart/magnet drops; evolutions appearing as a gold card.

### C2. Dopamine is about *anticipation*, not the reward
Craving peaks in the half-second before the outcome is revealed. ([neurolaunch](https://neurolaunch.com/psychology-of-slot-machines/))
- **Ours:** chest reveal has a short suspense (slow-mo + chime → reveal list); level-up cards flip in with stagger; evolution card glows before you read it.

### C3. Near-miss effect
Almost-winning activates reward circuitry nearly like winning and increases motivation to continue. In *skill* games a near-miss is honest information ("I really did almost make it") and is a legitimate, non-manipulative motivator. ([cat.chinesepowered](https://cat.chinesepowered.com/blog/game-design-psychology-understanding-player-motivation-and/))
- **Ours:** death screen always frames the gap to the goal: *"You survived 4:12 — 48 seconds from your best."* Boss at 9:00 dies with you at 10% HP. Achievements at 3:00 / 5:00 / 10:00 create near-miss targets.

### C4. Loss aversion & streaks (Kahneman & Tversky)
Losses hurt ~2× as much as equivalent gains; a streak converts a small daily reward into something you protect. But stacking streaks + timers + paid protection is where it turns exploitative. ([nerdbot](https://nerdbot.com/2026/08/18/the-psychology-behind-daily-rewards-in-video-games/))
- **Ours (light version, like Wordle):** Daily Run streak is a counter, not a contract — it never resets anything you earned, never sells a "saver", and shows 🔥N as an achievement. Daily is *additive*; normal runs are unlimited.

### C5. Goal-gradient effect (Hull)
Effort and engagement accelerate as the perceived distance to a goal shrinks; endowed (artificial) progress makes people start.
- **Ours:** XP bar always visible; meta-upgrade bars show "next level: 40/100 coins"; the run has a visible 10:00 countdown to dawn; first run earns enough coins for 3–4 upgrades (endowed progress into the meta).

### C6. Zeigarnik effect / completion urge
Unfinished tasks and incomplete sets occupy the mind.
- **Ours:** Codex with silhouettes ("???") for undiscovered weapons, passives, evolutions, characters; evolution hints shown as riddles; achievements list with progress.

### C7. Flow (Csikszentmihalyi)
Deep engagement when challenge rises with skill, with clear goals and instant feedback.
- **Ours:** a scripted 10-minute difficulty curve with escalating enemy tiers, swarm events, elites and bosses; dynamic feel via time-scale slow-mo on big moments.

### C8. Self-Determination Theory (Deci & Ryan): autonomy, competence, relatedness
Intrinsic motivation needs meaningful choice (autonomy), visible mastery (competence), and connection (relatedness). Wordle's "feeling of agency" — each guess narrows the space — is cited as a core reason it stuck ([concurate](https://concurate.com/how-wordle-went-viral/)).
- **Ours:** *Autonomy* — build choices each level-up, 4 characters, reroll/skip. *Competence* — numbers going up, damage pop-ups, power-fantasy arc from "one sword" to "screen-clearing storm", personal bests. *Relatedness* — shared Daily Run, spoiler-free share text, "compare with the person next to you".

### C9. Peak-end rule (Kahneman)
Experiences are judged by their peak and their end.
- **Ours:** death sequence: slow-mo, screen desaturation flash, big timer reveal, stat card, "NEW BEST" celebration or near-miss framing, coins flying to the counter, then a single dominant button: **ONE MORE RUN**.

### C10. Compounding (Media Psychology, adolescents, 2026)
Stacking several reinforcement mechanics compounds the pull beyond any single one. This is why we design the *system*, not a gimmick. We deliberately stop short of dark patterns (see ethics section).

### C11. Game feel / "juice" amplifies the loop
Continuous audio-visual feedback (pickup sounds, hit flashes, particles, screen shake) turns mechanical reinforcement into felt pleasure ([moxuprojects analysis of VS](https://www.moxuprojects.com/post/how-to-understand-game-design-a-behavioral-a-perspective)).
- **Ours:** synthesized SFX (no asset download), hit-stop, shake, flash, damage numbers, gem trails, low-HP heartbeat vignette.

### C12. Shareability as a growth loop
A spoiler-free result format makes sharing *socially safe* and turns every player into a discovery channel ([dinogame](https://dinogame.gg/blog/why-wordle-is-so-popular), [wordleanalyzer](https://wordleanalyzer.dev/blog/history-of-wordle)).
- **Ours:** compact text result (time · level · kills · build emoji · 🔥streak) with Web Share API / clipboard.

---

## Part D — Case studies

**Wordle (2021–22):** 90 players → millions. Four necessary conditions: once-a-day scarcity, the same puzzle for everyone (synchronous shared experience), spoiler-free emoji grid, no app/no login. Calibrated difficulty (hard enough to fail, easy enough to mostly win). Light streak. "Wardle designed a viral mechanism, not just a game."

**Vampire Survivors (2022):** one verb (move); no tutorial; first level-up within ~60 s; XP gems every second; random 3-choice upgrades = variable reward *with* agency; weapon evolutions = secrets; permanent unlocks = "every run unlocks something". Low skill floor, high ceiling; 10-minute runs that feel like nothing. Reviewers call it "the purest Skinner box" — and it was beloved, not resented, because it is *fair*: no energy, no ads, no paywalls.

**Suika Game (2023):** visual clarity → perfect for streaming; honest near-misses ("almost a watermelon"); emergent chain reactions → clips; cute faces → all ages; short sessions → "just one more".

---

## Part E — Portal technical & policy requirements (must pass review)

**CrazyGames (SDK v3)** — [docs](https://docs.crazygames.com/), compliance checklists from shipped titles ([Slide & Paint](https://github.com/ChickabeeJJ/Slide-Puzzle), [Space Scrapper](https://github.com/Ceomai/Space-Scrapper-CrazyGames)):
- Load `https://sdk.crazygames.com/crazygames-sdk-v3.js`; `await SDK.init()` on the loading screen (with timeout so loading never blocks).
- `loadingStart/loadingStop` around boot; `gameplayStart` only after loading stops and when the player has control; `gameplayStop` on pause, menus, level-end, dialogs, ads, tab hidden. Events must be de-duplicated (no start-after-start).
- `happytime()` sparingly (first boss kill, evolution, winning).
- Ads: `requestAd('midgame')` only at natural breaks (e.g. between runs), platform controls frequency; `rewarded` strictly opt-in, grant only on `adFinished`; mute + pause during ads; game must continue if ads are blocked/disabled.
- Data module for saves (falls back to localStorage). Respect `settings.muteAudio`.
- Never bind **Esc**; no custom fullscreen button; respect safe-area insets; iOS audio unlock on gesture; `user-select:none`.
- Initial download ≤ 50 MB (≤ 20 MB for mobile homepage); no external links, no external ads/logins, no other portal's branding or "more games" buttons.

**Poki (SDK v2)** — [sdk.poki.com/html5](https://sdk.poki.com/html5), [requirements](https://https://sdk.poki.com/new-requirements.html):
- Load `https://game-cdn.poki.com/scripts/v2/poki-sdk.js`; `PokiSDK.init()`.
- `gameplayStart()` on the player's first input (not on load); `gameplayStop()` on any interruption (pause, menu, level end, cutscene); never twice in succession; nothing fires during ads.
- `commercialBreak()` **only when exiting a pause / starting a new run** before `gameplayStart()`; `rewardedBreak()` opt-in, one video per reward, mute + disable input during ads.
- Rewarded buttons: clear video icon, never green, never positioned to trick clicks. Ad-blocker: game stays fully playable, no custom messaging, no reward if not shown.
- No external links, no other-portal branding; prevent default browser behaviours (context menu, scroll, text selection).

**Both:** iframe-safe, mobile + desktop, instant load, no login wall, works with ad blockers, pause on blur.

---

## Part F — Synthesis: 12 design laws for our game

1. **Playing in <3 seconds, first kill in <3 s, first choice in <12 s.** One tap from title to gameplay. No tutorial text beyond "move".
2. **One verb.** Move. Everything else is automatic; all decisions are *build* decisions.
3. **A reward every few seconds, a decision every ~30 s, a jackpot every ~60–90 s** (elite → chest), a set-piece every 3 min (boss/swarm).
4. **Random, but chosen by the player.** Variable rewards always arrive as *choices* (agency), never as passive rolls — except the chest, which is the deliberate slot-machine moment.
5. **Visible numbers going up** everywhere: damage pop-ups, XP bar, kill counter, level, coins, best time.
6. **Every run ends with a near-miss or a new best** — frame the gap to the next milestone explicitly.
7. **Every run leaves something behind** — coins → permanent upgrades → next run starts stronger (endowed progress into the meta).
8. **Something is always undiscovered** — codex silhouettes, evolution riddles, locked characters.
9. **One shared moment per day** — seeded Daily Run, same for everyone, spoiler-free share, light streak.
10. **Death in <1 s, rebirth in <1 s.** Restart is instant and the primary button is always ONE MORE RUN.
11. **Respect the player**: no energy, no forced ads, no pay-to-skip, no punishing streaks, no guilt copy. Fairness is why VS was loved, not resented.
12. **Look good at a glance** — clear silhouettes, readable colours, satisfying pops; streamable chaos.

---

## Sources
- CrazyGames FAQ & docs — https://docs.crazygames.com/faq/
- GamesBeat: CrazyGames 35M MAU — https://gamesbeat.com/crazygames-hits-35m-users-for-browser-games-and-launches-social-multiplayer-features/
- Pathmonk interview (CrazyGames marketing) — https://pathmonk.com/web-gaming-marketing-insights-rafael-morgan-from-crazy-games/
- Poki via CB Insights — https://www.cbinsights.com/company/poki
- Super League "Renaissance of Instant Play" summary — https://www.stocktitan.net/news/SLE/new-super-league-white-paper-sizes-up-the-web-s-most-overlooked-ad-foyzxlbip2g8.html
- Poki vs CrazyGames 2026 — https://tech-insider.org/ie/free-games-online-poki-vs-crazygames-vs-itch-io-2026/
- Web-game opportunity report (benchmarks) — https://github.com/pocketagent98-ai/html5-game-opportunity-report
- Game KPIs 2026 — https://zorka.agency/blog/13-mobile-game-kpis-to-actually-matter-in-2026
- Why HTML5 games boom / unblocked — https://winrogames.com/blog/guides/why-html5-games-are-more-popular-than-ever
- No download, no waiting — https://onlinegamespix.com/blog/no-download-no-waiting-why-browser-games-still-hit-in-2026
- Variable reward schedules — https://www.teachboston.org/variable-reward-schedules-gambling/
- Daily rewards psychology — https://nerdbot.com/2026/08/18/the-psychology-behind-daily-rewards-in-video-games/
- Mobile-game psychology (fun vs manipulative table) — https://cat.chinesepowered.com/blog/game-design-psychology-understanding-player-motivation-and/
- Slot-machine psychology / near-miss — https://neurolaunch.com/psychology-of-slot-machines/
- Wordle virality — https://concurate.com/how-wordle-went-viral/ · https://wordleanalyzer.dev/blog/history-of-wordle · https://dinogame.gg/blog/why-wordle-is-so-popular
- Vampire Survivors design analysis — https://www.kokutech.com/blog/gamedev/design-patterns/power-fantasy/vampire-survivors · https://www.moxuprojects.com/post/how-to-understand-game-design-a-behavioral-a-perspective · https://bullethaven.com/blog/BlogPost3_VampireSurvivorsEffect
- Suika Game virality — https://fruitmerge.one/game-history
- Poki SDK docs & requirements — https://sdk.poki.com/html5 · https://sdk.poki.com/new-requirements.html
- CrazyGames compliance examples — https://github.com/ChickabeeJJ/Slide-Puzzle · https://github.com/Ceomai/Space-Scrapper-CrazyGames
