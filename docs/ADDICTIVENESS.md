# Engagement Director — research, model, tuning, ethics

> Final pass on *One More Run*: make the loop as compelling as the research supports, build a system that **scores how addictive a session is** and **where in a run a death is most "profitable"** for retention, and keep every lever on the right side of the dark-pattern literature.

Code: `game/js/director.js` (Director + hook score), `game/js/config.js` → `OMR.DIRECTOR` (all tuning), `game/js/save.js` → `OMR.Engagement` (session bookkeeping), hooks in `game/js/game.js`, presentation in `game/js/ui.js`. Verification: `tests/engagement.js`, `tests/dom_flow.js`.

---

## 0. TL;DR — what ships

| System | What it does | Player-facing? |
|---|---|---|
| **Intensity** (L4D Survivor-Intensity analogue) | Hidden 0–1 float: ↑ on damage taken and kills near the player, ↓ over time | No |
| **Pacing cycle** (L4D) | build → peak (3–5 s) → fade → relax (30–45 s) modulates **spawn density only**; bosses exempt; forced relax after a boss kill | Felt, not shown |
| **Death window** ("most profitable to kill") | 0–1 score of *now*: past the midpoint of the visible goal · run ≥ ~65 % of previous best · payout ≥ 60 % of the next price · in the thick of a fight. When ≥ 0.55 the spawner leans in (+25 %, capped) | No |
| **Near-miss generator** | A lethal hit inside the window becomes a one-per-run **"Death's door"** save at 1 HP with ~30 % probability | Yes — "DEATH'S DOOR" + banner + results line |
| **Hook score** ("addictiveness factor") | 0–100 from behaviour only: restart rate 35 %, runs/session 20 %, deaths-in-window 25 %, session length 10 %, daily streak 10 % | Yes — **Comeback meter** on results |
| **Endowed progress** | The next hero's saving bar (and level-0 upgrade pips) start at 40 % with a stated reason ("Night-watch bonus"), only when the bar would otherwise read empty | Yes |
| **Goal framing** | Night track under the timer (fill + boss ticks, turns gold past the goal midpoint); results line switches "progress made" ↔ "remaining"; near-record framing within 60 s of best | Yes |
| **Opt-out** | Pause → **Pacing** toggle: fixed spawn rate, no near-miss generator | Yes |

Everything is bounded, deterministic in form (random only in durations/chance), and **never** touches enemy stats, drops, prices, or outcomes. With `director.js` deleted the game runs exactly as before.

---

## 1. What the research says

### 1.1 Pacing — the AI Director (Valve, *Left 4 Dead*)
Mike Booth's GDC 2009 talk ("The AI Systems of Left 4 Dead"): a single **Survivor Intensity** float rises with damage taken (proportional), incapacitation and infected deaths near the team (inverse distance), and decays when nothing is happening. The Director cycles **Build Up → Sustain Peak (3–5 s) → Peak Fade → Relax (30–45 s)**; in Relax there are no wanderers, mobs or specials. Key quotes that shaped the model: *"constant combat is fatiguing; long inactivity is boring; unpredictable peaks/valleys are compelling"*; it *"adjusts pacing, not difficulty — amplitude unchanged, frequency modulated"*; **boss encounters are not affected by pacing**; L4D2 hands out more health items when the team is low.

→ Our Director modulates **spawn density only**, holds the state machine while a boss is up, forces a relax after a boss kill, and eases density 15 % at low HP (a lighter screen, never a save — the enemies already spawned still hit).

### 1.2 The near-miss
Clark, Lawrence, Astley-Jones & Gray (2009, *Neuron* 61(3):481): near-misses are rated *less pleasant* yet increase "want to continue", recruit win-related circuitry (ventral putamen, anterior insula), and **only do so under personal control**. Kassinove & Schare (2001): persistence peaks at **~30 % near-miss frequency** (inverted U vs 15 % / 45 %). Counter-evidence we respect: Pisklak, Yong & Spetch (2020) failed to confirm the reinforcing effect; Billieux et al. (2012) found it depends on skill-oriented beliefs. The implication is explicit in our design: the near-miss must be *earned by play* (inside the window = the player was actually doing well), must be rare (30 %), and never twice per run. A near-miss that passes *through* the payline (you hit 0 and survive at 1) is the variant Clark found most motivating — hence "Death's door" rather than "you almost survived".

### 1.3 Endowed progress & goal-gradient
Nunes & Drèze (2006, *JCR* 32(4):504): a 10-stamp card with 2 stamps pre-filled achieved **34 % completion vs 19 %** for an 8-stamp card requiring the same 8 purchases; the effect **disappears without a stated reason**. Kivetz, Urminsky & Zheng (2006): effort accelerates with proportional distance remaining (café: 15.6 → 12.7 days between purchases as the card fills). Koo & Fishbach (2012) *small-area hypothesis*: emphasise **progress made** early and **remaining** late — the reference point flips at the midpoint. Hull (1932) is the origin of the goal-gradient.

→ Endowed bars with a stated reason, only for the *next* goal, only when they would otherwise be empty; night track + results line flip framing at the goal midpoint; the death window is hard-gated to the second half of the current goal.

### 1.4 Dynamic difficulty — what works and what breaks
Hunicke & Chapman ("Hamlet", AIIDE 2005): intervene when P(death) > 40 %, keep mean HP in a 60 ± 15 "comfort zone", prefer **proactive** (off-stage spawn) adjustments — reactive ones feel "schizophrenic". Hunicke (2005, "The case for dynamic difficulty adjustment games"): visible rubber-banding breaks immersion and invites exploits. Andrade, Ramlochan & Gorman (Segerstedt 2016 study, zombie survival DDA): more zombies → higher flow/immersion/enjoyment, health adjustment → more frustration; players who *notice* DDA exploit it. Wilson, Shenhav, Straccia & Cohen (2019, *Nature Communications* 10:4646): the **Eighty Five Percent Rule** — learning is fastest at ~15.87 % error.

→ Only the *perceived-fair* lever (density) is used; amplitude (stats) is untouched; changes happen between fights, never mid-swing; the Director is bounded to [0.5, 1.9]×; and the 85 % rule is used as a *design target for the death curve*, not a clamp on outcomes. Zynga's adaptive "sawtooth" patent (US20130310334A1 — cited from a secondary blog, number unverified) describes the same cycle of challenge/relief scaled to skill; it's the commercial version of what L4D did for feel.

### 1.5 When to end a run — peak-end and the fail moment
Kahneman, Fredrickson, Schreiber & Redelmeier (1993): 69 % chose to repeat the *longer* cold-water trial because it ended slightly warmer; retrospective evaluation ≈ peak + end (duration neglect). Fredrickson & Kahneman (1993): peak + end accounted for 94 % of judged affect. 2022 meta-analysis (174 effect sizes): peak–end association r ≈ 0.58 — large, though comparable to the average experience, so a good ending does not rescue a poor middle. Industry data on rewarded "continue" placements (vendor blogs: AppSamurai, Audiencelab, playableadsmaker): the **continue-after-fail** is the strongest rewarded placement (claimed 50–70 % watch rates; claimed D1 60 % vs 35 % for continue vs quit) — treat as vendor numbers, but the direction is consistent: *the fail screen is the highest-value moment in the loop*.

→ A death **at a peak** (high intensity) is the right death — the score rewards "in the thick of it", never penalises it. The run's end is staged: slow-mo death → results with the goal framed → one-tap restart → (portal) midgame ad decision at restart. The results card is designed as the *end* of the peak-end pair.

### 1.6 The restart loop and meta-progression
*Vampire Survivors*: hard 30-minute cap (a short run "never competes with a long commitment"), **every run banks gold** regardless of outcome, hundreds of unlock conditions so "most runs trip at least one", randomised builds so runs are worth describing. *Hades*: death *is* the story; between-run dialogue reframes failure as participation. Roguelite synthesis: "every run counts for something", "there is always a reason for one more run because the next upgrade is close".

→ Coins from every run (already in place), next-goal line on results, ≤ 10-minute runs, the hook score rewards *restarts* above everything else.

### 1.7 First session
GameAnalytics 2025 (11,600 games): median D1 ≈ 22 %; most churn happens in the first session. Practitioner consensus (blogs): get to the core loop in ≤ 60 s, first meaningful reward in the first session, time-to-first-win < ~90 s; first-session completion correlates with D2 (claimed 3–4×). Clash Royale's "aha" = a real battle won inside 90 s.

→ First-run grace (window closed until 115 s), no peaks/relaxes before 40 s, first 20 s untouched, and the run *starts* immediately (title → play, no tutorial gate — already the case).

### 1.8 What the portals measure
CrazyGames Basic Launch KPIs (docs.crazygames.com): **10+ min average play time**, **10–15 % D1 retention**, **80 %+** of page visits converting to a ≥ 1-minute play, load < 10 s, build < 20 MB. Poki playtest bar: **3+ min average playtime, 25 %+ of plays over 3 minutes**; scale to 16:9; no ads but Poki's.

→ The hook score's targets (`targetRuns 6`, `targetSessionMin 10`) are set to the CrazyGames "successful title" numbers so the meter reads 100 exactly when the portal KPI is met.

### 1.9 Loss aversion & endowment — used sparingly
Kahneman & Tversky (1979); Brown, Imai, Vieider & Camerer (2024) meta-analysis: λ ≈ 1.96 (median ~1.7, wide spread); Gal & Rucker (2018): part of "loss aversion" is status-quo preference. Kahneman, Knetsch & Thaler (1990) mug experiment: ownership doubles the asking price.

→ Used only as *framing* ("N coins from X", "0:19 from the Slime King"), never as a penalty (no energy, no decaying streak, no expiring anything — see GAME_DESIGN §12).

### 1.10 The line — dark patterns and deceptive design
FTC v. Epic Games (2023): $245 M refunds for dark patterns (unintuitive button arrangements, counter-intuitive flows), $72 M+ paid out by 2023. EU: UCPD "material distortion", DSA prohibits dark patterns that impair free/informed decisions, a Digital Fairness Act is in discussion covering *addictive design*; UK ICO Children's Code bans nudge techniques; AI Act bans subliminal/manipulative techniques. Kocyigit et al. (2024): "addictive design" = intentional exploitation of socio-emotional weaknesses (FOMO) for compulsive use. ACM PACM HCI 2026 (UK adults): the "Dark Pattern Paradox" — players clearly identify deliberate tactics yet loot boxes stay enjoyable; loot-box use predicts IGD.

→ Our guardrails (§6). The distinguishing rule we adopt: **it is a dark pattern if it acts on the player's weaknesses without their knowledge or against their stated will; it is design if it paces a fair game and can be switched off.**

---

## 2. The model

### 2.1 Intensity `I ∈ [0, 1]`
```
on damage:  I += 0.018 × (% maxHp lost)            (a 10 % hit ≈ +0.18)
on kill:    I += 0.05 × (1 − d / 150)              (d = px from the player; 0 beyond 150 px)
per second: I −= 0.04  (+0.16 while in relax)
floors:     0.18 while building after 20 s · 0.30 at low HP · 0.50 while a boss is up · +0.30 spike when an elite appears
```
Calibrated so that **sustained combat (≥ ~1.2 kills/s near the player) out-paces decay** and a peak builds in 5–10 s; a single hit is meaningful but never peaks the run by itself. (First calibration had kill gain 0.012 vs decay 0.055 — it needed > 4.5 kills/s just to break even and an elite was the only thing that ever triggered a peak. Caught by `tests/engagement.js`.)

### 2.2 Pacing cycle
```
build : I ≥ 0.35 and t ≥ 40 s and ≥ 8 s since the last peak          → peak
peak  : holds 3–5 s                                                   → fade
fade  : 1.6 s                                                         → relax
relax : 30–45 s (×0.8 after a boss kill)                              → build
boss up: state machine held; rate = 1.  endless: rate = 1.  t < 20 s: rate = 1.  t < 40 s: rate = 1.
```
Density by phase: build 1.0 · peak 1.6 · fade 1.15 · relax 0.55. Window open → ×1.25 (lean-in); window closed and not in a peak and past the grace → ×0.88 (relief, so the post-boss stretch stops being the cheap-death zone); then `clamp(rate, 0.5, 1.9)`, then ×0.85 at low HP. Peaks are never relieved — amplitude is preserved, only the frequency of pressure moves (L4D).

### 2.3 The death window — "where it is most profitable to kill the player"
Honest framing first: **the Director cannot choose when a player dies.** It can (a) make the good moments *slightly* more dangerous than the bad ones (lean-in ×1.25 when the window is open, mild relief ×0.88 in non-peak phases when it is closed), (b) convert some lethal hits at the best moment into a save (near-miss), and (c) make whatever moment the death lands in *mean* something (framing). Those three nudge the distribution of deaths toward the profitable region without ever producing an unfair one — but the content's own hazard curve (bosses) dominates where deaths land, and that is fine: a death while fighting a boss *is* the profitable death, because the boss is the visible goal.

```
gate:  t ≥ 90 s (+25 s on the very first run)   and   goal.frac ≥ 0.5
score = 0.40·g + 0.20·b + 0.25·c + 0.15·f          (0 if the gate fails)
  g = (goal.frac − 0.5) / 0.5                 progress through the second half of the current goal (boss or dawn);
                                              while a boss is alive the goal frac is 0.9 — the goal of a segment is BEATING its boss, so dying mid-fight is the strongest near-miss, never a "cheap" death
  b = clamp((t / prevBest − 0.4) / 0.25)      run vs previous best (0.5 when there is no best yet)
  c = clamp(payout / price / 0.6)             payout = bank + coinsFor(run) — the number the results screen credits
                                              price  = the next visible price (cheapest locked hero, else cheapest upgrade)
  f = clamp(I / 0.25)                         "in the thick of it"
window open ⇔ score ≥ 0.55  →  spawn rate ×1.25 (capped)  and  near-miss generator armed
```
Reading: a death is most profitable when the player is **late in a visible goal**, the run is at least ~⅔ of their best, the run **banks something that matters** (both "N coins short" and "now you can afford it" are strong endings; a tiny payout is a weak one), and it happens **in a fight**. Every factor is monotone and bounded; the score is 0 before the goal midpoint, so the Director never leans into the first half of a goal — that is where a death feels cheap.

### 2.4 Near-miss generator
```
armed when window open;  P(save) = 0.30;  once per run;  never before 60 s;  ≥ 60 s between saves
save:  hp = 1, invuln 1.6 s, gold flash, "DEATH'S DOOR" text, banner "Death's door · 1 HP", revive SFX
later: results line "Death's door saved you once · 0:35 from the Slime King"
```
Off when Pacing is off.

### 2.5 Hook score — the "addictiveness factor" (0–100)
```
inputs (observable behaviour only):
  restartRate      restarts after a death ÷ deaths (1 = every death led to another run)
  runsPerSession   runs in the current session (30-min idle gap starts a new one)
  deathsInWindow   share of deaths that landed inside the death window (target 0.30)
  sessionMinutes   play time this session
  streak           daily-run streak (days)
score = 100 × Σ  weight_k × clamp(input_k / target_k, 0, 1)
weights/targets: restart 0.35/1.0 · runs 0.20/6 · window 0.25/0.30 · session 0.10/10 min · streak 0.10/7
```
Why these weights: the restart is the loop's actual unit (CrazyGames' 10-minute average is ~2–3 runs back-to-back), so it dominates; the window share is the Director's own objective and is measurable; runs/session and minutes are the portal KPIs; the streak is kept light because punishing streaks are on the guardrail list. **Nothing the Director did enters the score** — only what the player did. It is shown as the *Comeback meter* on results (value + bar + one hint naming the nearest lever), never as a dev panel.

### 2.6 Endowed progress
Next hero's bar: `earned` = coins/price; if `earned < 40 %` an overlay of `40 % − earned` is added and labelled **"Night-watch bonus +N %"** (Nunes & Drèze: the stated reason is mandatory). Only the *next* hero (the one the results line names), never a far-away goal; the bar never reads complete. Upgrades: a level-0 track the player cannot yet afford shows its first pip half-lit with the same label.

### 2.7 Results framing (small-area hypothesis + near-record)
- Won / beyond dawn → "You made it" / "Beyond dawn".
- Within 60 s of the previous best → "0:19 from your best" (near-record, loss-aversion framing kept short).
- Else → "0:55 **from** the Slime King / the Bone Lord / the Doom Brute / dawn" — *remaining*, because by then the run is past the midpoint of a goal.
- Night track under the HUD timer: fill = elapsed, three ticks = the bosses; turns **gold** once the next goal's midpoint is passed.

---

## 3. Tuning table (`OMR.DIRECTOR`)

| Constant | Value | Why |
|---|---|---|
| `intensity.damageGain` | 0.018 / 1 % | A 10 % hit ≈ +0.18; two big hits in a row approach a peak, one doesn't |
| `intensity.killGain` / `killRadius` | 0.05 / 150 px | ≥ 1.2 kills/s near the player out-paces decay (0.04/s) → peak in 5–10 s |
| `intensity.decay` / `decayRelax` | 0.04 / +0.16 | Relax drains intensity fast so the next build starts low |
| `intensity.eliteSpike` | 0.3 | An elite appearing is a "special" — a spike, not a hold (an elite you run past must not freeze pacing) |
| `pacing.buildTarget` | 0.35 | Reachable only through actual combat |
| `pacing.sustain` / `fade` / `relax` | 3–5 s / 1.6 s / 30–45 s | L4D's numbers verbatim |
| `pacing.spawnRate` | build 1.0 · peak 1.6 · fade 1.15 · relax 0.55 | Peaks are noticeable, valleys are a real breather; never a wall (cap 1.9) |
| window lean-in / relief | ×1.25 open · ×0.88 closed (non-peak, past grace) | A 1.42× pressure ratio between the profitable half of a goal and the rest; subtle at 1 s spawn intervals, invisible in play |
| `pacing.minRelaxGap` | 20 s | No relax right after a relax |
| `pacing.firstPeakAt` | 40 s | The opening minute stays vanilla (first-session grace) |
| `window.minTime` / `firstRunGrace` | 90 s / +25 s | Never a "profitable" death in the first session's first two minutes |
| `window.runVsBest` | 0.65 (ramp from 0.4) | A death must read as a near-record, not a regression |
| `window.coinLow` | 0.6 | Full pull once the run's payout ≥ 60 % of the next price |
| `window.goalMid` | 0.5 | Hard gate — goal-gradient switches to "remaining" past the midpoint |
| `window.flowLow` | 0.25 | Full "in the thick of it" credit; high intensity never penalised (peak-end) |
| `nearMiss.chance` / `minGap` / `minTime` | 0.30 / 60 s / 60 s | Kassinove & Schare's 30 % persistence optimum |
| `hook.*` | see §2.5 | Targets = CrazyGames "successful title" KPIs |

---

## 4. What the player sees — and doesn't

**Sees:** the night track (gold past the midpoint), Death's door (once, maybe), the results line ("0:19 from your best" / "0:55 from the Slime King" / "Death's door saved you once · …"), the Comeback meter (0–100 + one hint), the "Night-watch bonus" on the next hero's bar, the next-goal coin line, and the **Pacing** toggle.
**Doesn't see:** intensity, the phase, the window score, the lean-in, the near-miss probability. Nothing about enemies, drops or prices ever changes, so there is nothing to catch.

---

## 5. Verification (`node tests/engagement.js`, part of `npm test`)

- Window function: gated before 90 s / before the goal midpoint / on the first run; every factor monotone in its documented direction; bounded [0, 1] across the whole run.
- Near-miss: once per run, never before 60 s, never outside the window, statistically 30 % of in-window deaths over 2,000 trials.
- Pacing: a full `build>peak>fade>relax>build>peak…` cycle inside 150 s; rate ∈ [0.55, 1.60] observed, hard-bounded [0.5, 1.9]; bosses hold the machine and force a relax when they die; endless and the first 20 s are vanilla.
- Density reaches the engine: an immortal 150 s run spawns 304 enemies with the Director vs 241 without.
- Death's door end-to-end: lethal hit inside the window → 1 HP, playing, flagged; next lethal hit kills.
- Monte-Carlo (paired variable-skill circle bots; `ENGAGEMENT_MC=160` for the one-off large sample quoted here): average run length **ON 3:24 vs OFF 3:19** (the Director never shortens runs — the post-boss relax and the relief lengthen them slightly); near-miss saves **38/160 runs** (≤ 1 per run, a minority of in-window lethal outcomes; 30.1 % of in-window lethal hits saved over 4,000 trials); spawn rate within [0.5, 1.9] in every run. The bots die to bosses, i.e. at the goal, which the window model now counts as the profitable moment — the earlier goal definition (next boss as a *point* to reach) scored those deaths as cheap and was wrong; the paired time-proxy comparison is what exposed it. Small-N runs are seeded and deterministic; read the death-share numbers as informational, the bounds and run-length checks as the assertions.
- Opt-out: Pacing off → rate fixed at 1, state machine idle, no saves, window score still computed for the results framing.
- Rewarded revive round-trip: `finishRun → revive → finishRun` counts the run exactly once in the hook ledger.
- `tests/dom_flow.js` (real `index.html` in jsdom): comeback meter visible with value, fill and hint; near-miss line frames a goal; endowed bar + stated reason on the next hero only; endowed upgrade pip; restart recorded; Death's door banner and results line; pacing toggle round-trips.

---

## 6. Ethics guardrails — what this system never does

1. **Never changes stats, drops, prices, crits, or any outcome** — only spawn density within [0.5, 1.9]×.
2. **Never saves or kills on purpose** — the near-miss is a 30 % chance, once per run, only when the player was genuinely doing well; a lethal hit is otherwise a lethal hit.
3. **Never visible as favouritism** — bosses and endless are exempt; the first 20 s and the first-run grace are vanilla.
4. **Disclosed and optional** — this document is in the repo; the pause menu has a Pacing toggle.
5. **No dark patterns from the literature's list**: no energy/lives, no forced or disguised ads (the only ad moment is the portal-standard opt-in at restart), no loot boxes, no paid retries, no expiring or decaying streaks, no FOMO timers, no "playing by appointment", no fake urgency.
6. **The hook score measures the player, not the machine** — it cannot be raised by tightening the Director; only the player's own restarts, runs and return visits move it.
7. **Targets, not clamps** — the 85 % rule and the 30 % window share are tuning targets read off the test harness, never enforced per player.

---

## 7. Next steps (needs live data)

- A/B the lean-in (1.25× vs 1.0×) and the near-miss chance (0.30 vs 0.20) through the portal's Basic Launch dashboard: **average play time** and **D1** are the two numbers that decide; keep a holdout.
- Log per-run `deathWindow`, `nearMiss`, `hook` alongside `time` so the window share can be read from real deaths, not bots.
- If D1 is the bottleneck, the next lever is the *second session* (a visible reason to come back that is not a streak penalty — e.g. a "tonight's forecast" seed teaser), not more pressure inside the run.
