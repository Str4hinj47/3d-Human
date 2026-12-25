# RUNBOOK — from an empty editor to a playable knight

This is the one document to open. It has **both halves** of the job:

- **You** (the human): install the engine, save the map, get the art, play the game, decide when
  something is good enough.
- **Antigravity** (the agent): run one command, read the log, report. Nothing else.

Neither half works alone. The agent cannot install an engine, download a Fab pack, licence an asset,
or tell you whether the camera feels wrong. You cannot type Unreal's Python API from memory at 1 a.m.
The split is deliberately lopsided: **he does the typing, you do the deciding.**

If at any point you are not sure who should do something: if it involves a click you cannot describe
in one sentence, it is yours. If it involves reading a log line, it is his.

---

## 0. Why it is built this way

Two rules shape the whole project, and they exist because of exactly how you two work together:

1. **The C++ never knows an asset path.** Every asset reference and every tuning number is in
   [`asset_manifest.json`](../asset_manifest.json). So "give me a real knight" is *fill one line of
   JSON, re-run one command* — not *recompile the game*. The agent never has to invent a path; either
   a slot holds a path that exists, or the log says it does not.
2. **Combat is driven by timers, not animation.** The game is playable before a single art asset
   exists. Animation is added later and syncs *into* working gameplay instead of being the thing that
   makes it work. That is what stops "I imported a mesh and now nothing fights" — the classic first-week
   wall.

The consequence for you: **there is a working game before there is a knight**, and you should insist on
getting there before touching any art. Grey cylinder vs grey cylinder is the correct first milestone.

---

## 1. The folder, and what is off-limits

Open the **folder** in Antigravity. It contains one Unreal project:

```
KnightGame.uproject          ← double-click this to open the engine
Config/                      ← GameMode + input mappings (the wire step edits these)
Source/                      ← the game module that makes this a C++ project
Plugins/KnightCore/          ← ALL the gameplay code: stamina, combo, AI, boss, HUD
Content/Python/              ← the assembly scripts (kk, assemble.py, knightkit/)
asset_manifest.json          ← every asset slot + every tuning number  ← the only file you edit by hand
docs/                        ← this file, troubleshooting
README.md                    ← technical notes (verified vs unverified)
```

**Code Antigravity must never touch:** `Source/`, `Plugins/`, `Content/Python/`. If he "fixes" a
compile error there, you get a second, invisible bug and lose the ability to tell what broke.

**The only data file that changes during normal work:** `asset_manifest.json` — and you edit it, or
`kk("discover")` fills it in for you. Never by hand-typing a path you have not seen in the Content
Browser.

---

## 2. Before the first session — **you**, once

Nothing here is Antigravity's job. If you skip it, every later stage fails in a confusing way.

### 2.1 The hard gates (checked against Epic's 5.9 docs — these are not suggestions)

| Thing | Needs |
| --- | --- |
| OS | **Windows 10 22H2** or newer. Run `winver`: if it says 1909 / 2004 / 20H2 / 21H1 / 21H2, the 5.9 editor will not run. |
| RAM | 32 GB recommended; 16 GB will work for this project but builds are slow. |
| Visual Studio | **2022, version 17.14 or newer**, with *Desktop development with C++* **and** *Game development with C++*. |
| Windows SDK | 10.0.22621.0 or newer (tick it in the VS Installer → Individual Components). |
| GPU | DirectX 12 capable, current drivers. This project disables Lumen and Virtual Shadow Maps, so no RTX-class card needed. |
| Disk | Engine + project + shader cache ≈ 60 GB. SSD strongly preferred. |

Older 17.x Visual Studio cannot build 5.9, and the error it gives looks like a code error. That is the
single most common way this project "fails" on day one.

### 2.2 Install

1. **Epic Games Launcher** → *Unreal Engine* → *Library* → install **5.9** (5.8 also works).
2. Unzip `KnightGame.zip` to a **short path with no spaces**, e.g. `C:\Dev\KnightGame`.
   **Not** `Documents`, **not** OneDrive: path length and file locking cause build failures that look
   like code bugs.
3. Double-click **`KnightGame.uproject`**. It will say *"modules are missing or built with a different
   engine version — rebuild?"* → **Yes**. First build takes a few minutes.
   If nothing happens: right-click the `.uproject` → *Switch Unreal Engine version* → 5.9.

**This is M1, and it is the only step where a real compile error can appear.** The gameplay code was
written against the 5.9 docs but never compiled — there is no engine where it was written. If it
builds, the riskiest part of the project is behind you.

**If the build fails:** don't debug it, don't let the agent touch it. `Window → Output Log`, set the
filter dropdown to *Errors*, `Ctrl+A`, `Ctrl+C`, and paste it to the person/assistant who wrote the
code. It will name the API that moved; it is usually a two-line fix.

### 2.3 First launch

The editor opens with an almost-empty level. **Do not run any `kk` command yet** — the builder edits
the *currently open level*, and level 0 must be a saved one.

1. `File → New Level → Empty Level`
2. `Ctrl+S` → save as **`/Game/Maps/Courtyard`** (create the folder `Maps` in the Content folder,
   name the level `Courtyard`).
3. `Window → Output Log` → bottom-left dropdown: change **`Cmd`** to **`Python`**.
4. Type `kk` and press Enter. If it says *NameError*, close and reopen the editor (the shortcut comes
   from `Content/Python/init_unreal.py`, which runs at editor start).

That is the whole setup. Expect to do it twice if you mistype the map path.

---

## 3. Session protocol — how the two of you actually sit down

1. **Open the Unreal project first**, then open the folder in Antigravity, with the two windows side
   by side. Order matters: if Antigravity starts first, he has no editor to talk to and will report
   "no `[KK]` lines", which looks like a broken project and is not one.
2. In the editor: `Window → Output Log`, dropdown on **Python**.
3. Give Antigravity **one stage at a time** (section 4). He runs the command, reads the log, reports.
4. You read the report, and either say "next stage" or paste the failure to the code author.

Two things he must not do, and two you must not do:

| He must not | You must not |
| --- | --- |
| Edit anything in `Source/`, `Plugins/`, `Content/Python/` | Ask him to "fix the compile error" |
| Invent or guess an asset path | Let him touch `asset_manifest.json` paths that were never in the Content Browser |
| Create Blueprints/materials/actors to work around a failure | Approve the next stage while a red line is open |
| Widen the MCP allow-list, or ask you to | Skip the editor restart after `wire` |

> **The MCP tool may be refused.** Some setups block Python through the MCP server by design. The fix
> is *not* to widen permissions — use the Output Log's Python console. Antigravity can read the log
> from the MCP tool or you can paste it. See `TROUBLESHOOTING.md` §2.

---

## 4. The stages

Each stage is: **what he runs**, **what the log should say**, **the stop sign**, **what you do**.
Do them in order. The stop sign is what decides whether you continue — not his opinion, and not
whether he says "done".

### Stage 1 — does it even load?  `kk("check")`

| | |
| --- | --- |
| **He runs** | `kk("check")` |
| **Green means** | `engine : 5.9...`, `project: C:\Dev\KnightGame`, then four lines reading `loaded` (`KnightCharacter`, `KnightConfig`, `KnightGameMode`, `KnightHUD`), then `Environment OK. Next: ...`. No red lines. |
| **Stop sign** | Any of the four says `MISSING`, followed by `FIX THIS FIRST: the KnightCore plugin is enabled but its classes are not loaded`. Also any `- ` line under it (that is the wiring check failing). |
| **You do** | Nothing. If red: the plugin did not compile or is not enabled — that is M1 again, paste the log. |

This stage also confirms the project wiring (GameMode path in `Config/DefaultEngine.ini`, `KnightCore`
enabled in the `.uproject`). It catches the "wrong GameMode" trap before you waste a play session on it.

### Stage 2 — wire the project  `kk("wire")`

| | |
| --- | --- |
| **He runs** | `kk("wire")` — safe to run twice, it reports `already correct`. |
| **Green means** | `GlobalDefaultGameMode` set, input mappings present, default map pointed at your level. |
| **Stop sign** | A warning that a file could not be written (usually the editor has it open, or the path is read-only). |
| **You do** | **Restart the editor.** Project Settings are read when the editor starts the game mode. Skip this and Play spawns Unreal's default pawn, and the smoke test fails for a reason that isn't real. |

### Stage 3 — what art exists?  `kk("discover")`

| | |
| --- | --- |
| **He runs** | `kk("discover")` |
| **Green means** | `assets under /Game: {...}` with a count, then `slot <name> auto-filled -> /Game/...`, ending in `--- discover summary ---`. On a fresh project: `nothing yet` and a summary of `none`. |
| **Stop sign** | `slot <name> N candidates, left empty on purpose:` — it lists them and refuses to guess. That is a question for you, not a failure. |
| **You do** | Decide, if it asks. That decision is yours: it is a question about which asset you want, not a technical one. |

### Stage 4 — build the data  `kk("config")`

| | |
| --- | --- |
| **He runs** | `kk("config")` |
| **Green means** | three lines `player/… team=PLAYER hp=120 swings=3 animated=…`, same for `enemy` (70) and `boss` (420). |
| **Stop sign** | `N manifest paths could not be loaded` — a slot points at an asset that is not there; the warning above it names which. |
| **You do** | Nothing. Damage/health numbers you want changed later go in the manifest's `tuning` block, never in code. |

### Stage 5 — build the level  `kk("level")`

| | |
| --- | --- |
| **He runs** | `kk("level")` |
| **Green means** | `--- courtyard ---`, then `spawned a PlayerStart`, `added lights to an empty level: ...`, `placed 8 roaming enemies`, `boss placed on the dais`, `level saved: /Game/Maps/Courtyard`, `--- build done ---`. |
| **Stop sign** | `could not create the floor slab` (nothing works without it), `skipped the automatic save because the level has no name yet` (see 2.3), or `could not assign DA_Enemy ... removing it rather than leaving`. |
| **You do** | Look at the viewport. Courtyard, not black, not empty. If it is black, the level already had a light that is broken — `TROUBLESHOOTING.md` §5. |

Re-running `level` deletes its own previous actors first, so it is safe to run again after changing the
manifest.

### Stage 6 — is it ready?  `kk("verify")`

| | |
| --- | --- |
| **He runs** | `kk("verify")` |
| **Green means** | `--- verdict ---` then `READY. Press Play: WASD move, mouse look, left click swings (3-hit chain), Space jumps.` Above it, sections `manifest slots`, `mesh / animation pairing`, `data assets`, `level`. |
| **Stop sign** | `NOT READY (n problem(s)):` plus a bullet list. **Trust the bullets** — each names the slot, file or actor. |
| **You do** | Paste the bullets, verbatim, to whoever wrote the code. They name the file or the slot. |

### Stage 7 — does it boot?  `kk("smoke")`

| | |
| --- | --- |
| **He runs** | `kk("smoke")` — or just `kk()`, which runs every step and ends with this. |
| **Green means** | Play In Editor starts, then a few seconds **after the command returns** the log prints `SMOKE TEST PASSED: GameMode, pawn, possession, AI and HUD all came up`. |
| **Stop sign** | `SMOKE TEST FAILED (n problem(s))` with reasons: wrong pawn, unpossessed pawn, no AI controller, no HUD, no spawn. `TROUBLESHOOTING.md` §4 has one entry per reason. |
| **You do** | **Play it yourself.** An agent can verify a pawn exists; only you can say the camera, the swing timing and the feel are right. WASD, mouse, left click ×3, Space. |

> **The verdict is late on purpose.** It needs frames to tick, so it cannot print before the command
> returns. Tell Antigravity: *"wait for the SMOKE TEST line, then report."* If it never arrives, press
> Stop and read the log — shader compilation on the first Play can eat the wait.

`kk()` = all seven stages. Run it once everything is green, so you know the whole chain is reproducible
from scratch.

---

## 5. What each command does, in one line (for you)

| Command | Plain meaning |
| --- | --- |
| `kk("check")` | Is the engine the right one, is the plugin compiled, are the classes visible to Python? |
| `kk("wire")` | Point Project Settings at this game mode and these keys. Idempotent. |
| `kk("discover")` | Search `Content/` and fill any slot that has exactly one obvious match. |
| `kk("config")` | Write the three DataAssets with the numbers from the manifest. |
| `kk("level")` | Build the greybox courtyard, spawn 8 guards + 1 boss, add lights and a PlayerStart. |
| `kk("verify")` | Go through everything and say READY or what is wrong. |
| `kk("smoke")` | Start Play, look at the running game, stop Play, print a verdict. |
| `kk()` | All of the above, in order. |
| `kk("help")` | List the steps. |

Log prefixes: `[KK]` is the builder talking. `[Knight]` is the C++ game itself (damage, AI, boss).
Warnings are survivable; `ERROR` is not.

---

## 6. Phrases to paste to Antigravity

Use these instead of explaining Unreal. He has been briefed on what they mean.

- `Run kk("check") and report every [KK] line. Stop after reporting.`
- `Run kk("wire") twice and confirm the second run says already correct.`
- `Run kk("level") then kk("verify"). Report the NOT READY bullets verbatim if any.`
- `Run kk("smoke") and wait for the SMOKE TEST line before reporting.`
- `Paste the full Output Log from the last [KK] line backwards to the error, no summarising.`
- `Do not change any file. Report only.`
- `That is not your job — stop and report what you see.`

And the one to keep on a sticky note: **`Report only. Do not fix.`**

---

## 7. Free art — this part is **yours**, always

The agent cannot buy, download, licence-check or retarget anything. Every MCP action happens *inside* an
already-open project; it has no browser and no Fab account. If this section is skipped, the runbook
silently becomes fiction and he will start inventing paths.

**Licensing in one line:** Fab/Marketplace packs are *per-seat* — you may ship a game containing them,
you may not publish the raw assets. So `Content/` is git-ignored except `Content/Python/`. Keep it that
way.

### 7.1 The cheapest real knight (do this first)

**Epic's Game Animation Sample** (Fab, free) — a mannequin with ~500 animations. It is the only pack you
need for M3 and M4:

1. Fab → search *Game Animation Sample* → free → *Add to project* → this project.
2. `kk("discover")` — it should find the skeleton + Anim Blueprint and fill `player.mesh`,
   `player.anim_class`, `enemy.mesh`, `enemy.anim_class`.
3. If it finds several candidates and refuses, read the list it prints and put the exact path into
   `asset_manifest.json` yourself (format: `/Game/Folder/Asset.Asset` — the name repeats after the dot).
4. `kk("config")`, `kk("verify")`, `kk("smoke")`.

Zero retargeting, because that pack is already on the UE5 skeleton. **This is the M3 milestone and it
should take one evening.**

### 7.2 Custom animations (M4) — Mixamo

Only after 7.1 works with the stock animations.

1. mixamo.com → free Adobe account → pick a sword-swing animation → *Download* → **FBX Binary**, 30 fps,
   *Without Skin*.
2. Drag the FBX into `Content/Characters/` in the Content Browser.
3. Import dialog: **Skeleton** = the skeleton from 7.1 (not *None*, and do not let it create a new one).
4. Right-click the imported animation → *Create → Create AnimMontage*. The montage is what the game
   wants, not the raw animation.
5. Put the montage path in `anims.attack_1` / `_2` / `_3`, run `kk("config")`, `kk("verify")`,
   `kk("smoke")`.

If `verify` says the montage is on a different skeleton than the mesh, do not assign it — retarget it
(UE 5.9: right-click the animation → *Retarget Anim Assets → Duplicate and Retarget*) or use a pack on
the same skeleton. That warning exists because a mismatched montage plays *nothing*, with no error.

### 7.3 The castle (M5)

**Quixel Megascans** / Fab freebies: stone walls, floor, arches. Grey boxes → kit pieces is pure
editor work: drag, rotate, snap. Nothing here needs code, and nothing here needs the agent.

Rule of thumb: **anything you can place with a mouse is yours.** The builder only places the things
that must be identical every time (the PlayerStart, the boss, the lights, the greybox).

### 7.4 Other slots

| Slot | Wants | Where |
| --- | --- | --- |
| `player.mesh` / `enemy.mesh` | Skeletal mesh | any character pack on the UE5 skeleton |
| `player.anim_class` / `enemy.anim_class` | **Anim Blueprint** (not a mesh) | ships with the character pack |
| `player.weapon_mesh` | Static mesh sword | defaults to the engine cube; fine until M5 |
| `anims.attack_1..3` | **Anim montages** | Mixamo → montage, or a combat pack |
| `anims.hit_react` / `anims.death` | Anim montages | optional; combat works without them |

---

## 8. Milestones — tick them in order

- [ ] **M1 — it compiles.** Editor opens; `kk("check")` says the four classes loaded. *The riskiest step.*
- [ ] **M2 — it is playable.** `kk("verify")` says READY and `kk("smoke")` says PASSED; you can kill a
      guard, a guard can kill you, the HUD counts down.
- [ ] **M3 — it has a knight.** Mesh + Anim Blueprint filled, `verify` confirms matching skeletons;
      the cylinder is a person who walks.
- [ ] **M4 — swings look like swings.** Three montages on `attack_1..3`.
- [ ] **M5 — the castle looks like a castle.** Grey boxes replaced with kit pieces.
- [ ] **M6 — it is a level.** More than one area, gates, patrols, a boss arena.

Do not skip forward. M4 before M3 is wasted retargeting, and M5 before M2 means you are decorating
something that does not run.

---

## 9. When something goes wrong — the escalation ladder

1. **A compile error, ever** → paste the whole log to the code author. Nobody in this loop debugs C++
   by guesswork, and the agent must not open `Source/`.
2. **`NOT READY` bullets** → paste them verbatim. Each bullet names the slot, the file or the actor.
3. **`SMOKE TEST FAILED`** → `TROUBLESHOOTING.md` §4 has one entry per reason, in order of likelihood.
4. **Anything about the editor itself** (viewport black, no input, long first Play) →
   `TROUBLESHOOTING.md` §1 and §5. These are editor facts, not code bugs.
5. **The agent reports something strange** → ask for the raw `[KK]` lines. Never accept a summary. Half
   of all "the tool is broken" reports are a stale editor, a stale copy of the scripts, or an agent
   paraphrasing.

Keep the log. Keep the log lines in the chat. The fastest fix is always the one that quotes what
actually printed.

---

## 10. The agent's brief — paste this once at the start of a session

The rest of this file is for both of you. **This section is written to Antigravity.** Paste it in on
day one; after that, the phrases in §6 are enough.

---

> You are the **runner** on an Unreal Engine 5.9 project. You do not design, and you do not write or
> edit code. A human beside you has written the code and the scripts, and will make every decision.
>
> **Your only job**
>
> 1. Run the step you are told to run.
> 2. Read the Output Log lines that start with `[KK]`.
> 3. Report exactly: which step ran, which `[KK]` lines were log / **warning** / **error**, and the
>    verbatim bullet list under any `NOT READY`.
> 4. Stop and wait.
>
> **How to run a step.** Output Log, bottom-left dropdown: switch from `Cmd` to **`Python`**, then type
> one of:
>
> ```python
> kk("check")
> kk("wire")
> kk("discover")
> kk("config")
> kk("level")
> kk("verify")
> kk("smoke")
> kk()
> ```
>
> `kk("smoke")` starts Play In Editor and stops it again by itself. Its verdict
> (`SMOKE TEST PASSED` / `SMOKE TEST FAILED: <reason>`) prints a few seconds **after** the command
> returns — wait for it before reporting. `kk()` runs every step, in order.
>
> If `kk` is not defined, the editor has not loaded `Content/Python/init_unreal.py` since its last
> start: ask the human to restart the editor, or use `import assemble; assemble.main(["check"])`.
>
> **Hard rules**
>
> - **Never edit** anything under `Source/`, `Plugins/`, `Content/Python/`, or `asset_manifest.json`.
>   That is the code. You are the hands, not the author.
> - **Never invent an asset path.** If a slot will not load, or a step prints candidates, say
>   "slot X needs a human decision, candidates listed above" and stop.
> - **Never create Blueprints, materials, variables or actors** to "fix" something. The builder creates
>   what the level needs, deterministically and idempotently.
> - **Never run `kk("level")` on an untitled level.** If a step says the level has no file name, ask the
>   human to save it as `/Game/Maps/Courtyard` first — saving an untitled level pops a modal dialog that
>   will hang you.
> - **Never leave Play In Editor running.** `smoke` stops it itself; if no `SMOKE TEST` line appears,
>   press Stop and report that the verdict did not arrive.
> - **Never upgrade the engine, add plugins, or change project settings** beyond what `kk("wire")` does.
> - **Never widen the MCP permissions**, and never ask the human to. If the Python toolset is refused,
>   the console in the Output Log is the way in.
> - If the editor reports a C++ compile error, copy the **full** output verbatim. Do not attempt a fix,
>   do not paraphrase, do not summarise "the important ones".
> - If a step prints a red line, stop there. Do not run the next step hoping it clears.
>
> **What you may say**
>
> - "Step `config` ran. 3 data assets written, 1 warning: `player.mesh` points at a missing asset.
>   Stopping."
> - "Compile failed. Full output pasted below. No changes made."
> - "Waiting for the `SMOKE TEST` line."
>
> **What you must not say**
>
> - "I've also added a simple Blueprint for the sword so it works."
> - "The mesh path is probably `/Game/Characters/Knight/...`."
> - "I fixed the AI by adding a nav mesh volume."
>
> Everything above is deliberate: one wrong asset path, or one "helpful" Blueprint, silently ruins a
> session and costs more to undo than it saved.
