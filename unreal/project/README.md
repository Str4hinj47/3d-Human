# KnightGame

**Starting from zero?** Open [`docs/RUNBOOK.md`](docs/RUNBOOK.md). It is the step-by-step manual:
what you install, what the agent types, and who does what at each stage. The rest of this file is
technical reference.

A medieval knight prototype for **Unreal Engine 5.9**: stamina-driven melee, a 3-hit combo with
input buffering, arc hit detection, roaming guards, a boss, and a greybox castle — **playable before
a single art asset exists.**

Two design rules make that possible:

1. **The C++ never knows an asset path.** Every asset reference and tuning number lives in
   [`asset_manifest.json`](asset_manifest.json). "Add a real knight" becomes "fill one slot, re-run
   one step".
2. **Combat timing is driven by timers, not animation notifies.** The game plays before animation
   exists, and animation later syncs into it instead of breaking it.

Same idea for the enemy AI: no Behavior Tree, no Blackboard, and **no navigation mesh** — enemies
steer directly. A `NavMeshBoundsVolume` created by a script gets no brush geometry, so navigation
silently never builds and every enemy stands still. That whole failure mode is removed rather than
worked around.

---

## Requirements (these are hard, checked against Epic's 5.9 docs)

| Thing | Needs |
| --- | --- |
| OS | **Windows 10 22H2** (64-bit) minimum. Run `winver` — if it says 1909/2004/20H2/21H1/21H2, the 5.9 editor will not run. Windows 11 recommended. |
| Visual Studio | **VS 2022 version 17.14 or newer** with *Desktop development with C++* **and** *Game development with C++*. Older 17.x cannot build 5.9. |
| Windows SDK | **10.0.22621.0 or newer** (part of the C++ game workload; check in the VS Installer's Individual Components). |
| GPU | DirectX 12 capable with current drivers. This project turns Lumen and Virtual Shadow Maps off, so no Shader Model 6 requirement. |
| Disk space | SSD for the project; the engine plus shader cache is large. |

Put the project somewhere short like `C:\Dev\KnightGame`. **Not** in `Documents` or OneDrive —
path length and file locking cause builds to fail in ways that look like code errors.

If your Windows 10 is older than 22H2, your options are: update Windows, or target UE 5.7 instead
(edit `EngineAssociation` in `KnightGame.uproject`). The 5.7 path is untested by me; the Python calls
used here are the stable ones.

---

## Setup, once

1. Clone this repo to `C:\Dev\KnightGame`.
2. Double-click **`KnightGame.uproject`**. It will report missing modules built with a different
   engine version and offer to rebuild — **yes**. First build is a few minutes.
   If nothing happens, right-click the `.uproject` → *Switch Unreal Engine version* → 5.9.
3. `File → New Level → Empty Level`, then `Ctrl+S`, save as `/Game/Maps/Courtyard`.
   The builder works on the open level, and it cannot save a level that has no name yet.
4. Output Log (`Window → Output Log`), change the bottom-left dropdown from `Cmd` to **`Python`**:

```python
kk()
```

`kk()` is registered by `Content/Python/init_unreal.py` and runs every step (it ends with the
smoke test, so a full run briefly starts and stops Play In Editor). If `kk` is not defined:

```python
import assemble; assemble.main()
```

Run one step at a time when you want to watch:

```python
kk("check")      # environment + plugin loaded?
kk("wire")       # GameMode + input mappings + default map (idempotent)
kk("discover")   # what art exists? fills unambiguous slots
kk("config")     # writes DA_Player / DA_Enemy / DA_Boss
kk("level")      # greybox courtyard + enemies + boss
kk("verify")     # READY, or exactly what is wrong
kk("smoke")      # start Play In Editor for ~3s and check what actually spawned
```

`kk("smoke")` is the only step that proves the game *boots*: it starts Play In Editor, waits a
couple of seconds of editor time, then reports on the player pawn, whether it is possessed, the
enemy AI controllers and the HUD — and stops Play again. **Its verdict arrives a few seconds
after the command returns**, as a `SMOKE TEST PASSED` / `SMOKE TEST FAILED: <reason>` line. `kk()`
runs it last, so a full `kk()` also ends with that verdict.

5. Press **Play**. WASD, mouse to look, left click swings a 3-hit chain, Space jumps.

First Play after a fresh project compiles shaders and can take several minutes. That is a one-time
cost; the second Play is seconds. `knight.DebugDraw 0` in the console hides the melee sweep spheres.

**Expected result:** you are a grey cylinder with a grey box sword, fighting eight grey cylinder
guards, with a boss on the dais and a health/stamina bar bottom-left. Everything after this is
dressing.

---

## Milestones, in order

- [ ] **M1 — it compiles.** Editor opens; `kk("check")` says all four classes loaded.
- [ ] **M2 — it is playable.** `kk("verify")` says READY **and** `kk("smoke")` says
      `SMOKE TEST PASSED`; you can kill a guard; a guard can kill you.
- [ ] **M3 — it has a knight.** `player.mesh` + `player.anim_class` filled and retargeted.
- [ ] **M4 — swings look like swings.** `anims.attack_1..3` filled with montages.
- [ ] **M5 — the castle looks like a castle.** Grey boxes swapped for environment kit pieces.
- [ ] **M6 — it is a level.** Multiple areas, gates, patrols, a boss arena.

Do not skip forward. M3 before M4 is wasted retargeting work.

---

## Adding real art

1. Install the pack in the Epic launcher → *Add to project*.
2. If the animation does not match your skeleton, **retarget once by hand**: right-click the source
   `IK Rig` → *Retarget Animations* → pick your skeleton. Expect to fix the arms; automated retargets
   pinch at the shoulders. This is a dialog, not something to automate.
3. Content Browser → right-click the asset → **Copy Reference** → take the `/Game/...` part.
4. Paste it into that slot's `resolved` field in `asset_manifest.json`.
5. `kk("config")`, then `kk("verify")`.

If a slot points at something that does not load, the builder says so and leaves the field empty
rather than pretending. That is intentional: a silently wrong asset path is the most expensive
mistake in this whole workflow.

Tuning numbers that decide how the game feels, in order: `impact_delay` (does the hit land when the
sword lands — this single number is most of the difference between good and off), `total_length`,
`reach`. Units are seconds and centimetres. `half_angle` is a half arc: 90 means anything within 90°
either side of forward, i.e. a 180° frontal swing.

Free things worth installing now: **Game Animation Sample Project** (motion-matching locomotion, free
on Fab), **Mixamo** sword animations (free, retarget them), Quixel Megascans, and whatever is free
this month on Fab.

---

## Working with an agent

Epic ships **Unreal MCP** in 5.8+: enable `Unreal MCP` + `All Toolsets`, run
`ModelContextProtocol.StartServer`, and the editor becomes an MCP server on `127.0.0.1:8000/mcp`.
Experimental, loopback-only, **no authentication** — never widen the bind address.

Use it to run scripts and read state, not to author. [`docs/RUNBOOK.md`](docs/RUNBOOK.md) is the
operating manual for both halves of the job — the human's stages and the agent's brief (§10, the part
to paste into the agent). Its job is to run one step, read the `[KK]` lines, report, and stop.

---

## What was verified, and what was not

Checked against Epic's 5.9 documentation and current Python API references, and fixed where they
disagreed with the first version of this code:

- A `TSoftObjectPtr`/`TSoftClassPtr` property takes a **loaded object or None** in Python — handing it
  an `unreal.SoftObjectPath` fails. The builder loads assets and assigns objects.
- `save_loaded_asset()` **returns True while writing nothing** when the package was never marked
  dirty. Every edit now calls `modify()` and saves with `only_if_is_dirty=False`. Without this, the
  DataAssets would exist and look correct while holding engine defaults.
- A script-created `NavMeshBoundsVolume` has no brush, so navigation never generates. Removed
  entirely in favour of steering.
- `Content/Python` **is** on `sys.path` automatically, and `init_unreal.py` is auto-run. Both are
  relied on, with a fallback in `assemble.py`.
- UE 5.9 embeds Python 3.13 (5.8 had 3.11). No 3.11-only syntax is used.
- An anim Blueprint's generated class path is `/Game/X/ABP_Y.ABP_Y_C`; the first version built it as
  `/Game/X/ABP_Y_C`, which silently resolved to nothing.
- The AI used an AI controller's control rotation to face its target — always zero for an AI, so every
  enemy would have swung facing world +X. Player-only now.
- Melee never uses a physics overlap query. It iterates `AKnightCharacter`s, applies reach + vertical
  tolerance + a facing cone + the team/`CanBeHitBy` gate, and calls `ApplyDamage` directly. Nothing
  depends on collision channels, which is exactly the sort of implicit setting that silently kills a
  script-built project.
- `bStartPlayersAsSpectators` and `bBlendPhysics` are no longer touched: both moved out of stable
  public API and the defaults were already what this code wanted.
- The mesh/anim skeleton pair is now compared in `verify`. A mesh and an Anim Blueprint from different
  packs is a silent, total animation failure — it is reported as NOT READY instead.
- `check` and `verify` both read the actual wiring: `GlobalDefaultGameMode` in `DefaultEngine.ini` and
  the `KnightCore` plugin entry in the `.uproject`. That is why a wrong GameMode shows up as a bullet
  instead of as a mystery DefaultPawn.
- Play In Editor can be driven from Python only through
  `LevelEditorSubsystem.editor_request_begin_play()/editor_request_end_play()`, observed from
  `UnrealEditorSubsystem.get_game_world()` on a `register_slate_post_tick_callback`. That is what the
  `smoke` step is.

The Python was additionally **executed** against a stubbed `unreal` module (nine scenarios: empty
manifest, real asset slots, a broken asset path, an untitled level, a refused property write, a healthy
playtest, a wrong-GameMode playtest, an AI-less playtest, and a mesh/anim skeleton mismatch).
That cannot prove Epic's API exists — only an engine can — but it proves the scripts are internally
consistent and fail in the places they should. The harness lives at `unreal/selftest.py` in the
project's parent repo.

**Not verified:** the C++ has never been compiled against a real engine install — there is none in
the environment that produced it. Treat **M1 as the deadline**. If it fails, the error names the API
that moved; paste the log and it is usually a two-line fix. Everything else above was checked
against documentation rather than assumed.

See [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md) for the specific failures this code is
designed to prevent, and what to do if one still appears.

---

## Git and licensing

- `Content/` is ignored except `Content/Python/`. Fab packs are **per-seat licences**: you may ship a
  game containing them, you may not publish the raw assets, so keep them out of any public repo.
- `Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/` are ignored.
- Use Git LFS if you insist on versioning `.uasset`. Perforce, or "don't", is less painful for one
  person.
- Commit before letting an agent touch the editor. That is Epic's own advice for MCP too.
