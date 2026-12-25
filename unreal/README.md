# KnightGame — engine-ready project, waiting for a Git home

`project/` **is** an Unreal Engine 5.9 project. Not a patch set, not a kit to copy into a template:
its own `.uproject`, game module, plugin, config, editor scripts and docs.

Read **[`project/docs/RUNBOOK.md`](project/docs/RUNBOOK.md) first** — the step-by-step manual for
both of you: what you install, what the agent types, who does what at each stage, how to get free art.
Then [`project/README.md`](project/README.md) for technical reference and
[`project/docs/TROUBLESHOOTING.md`](project/docs/TROUBLESHOOTING.md) for failures and fixes.

---

## Publishing it (2 minutes)

I could not create the GitHub repository from here: this sandbox's GitHub token can read and push,
but `POST /user/repos` returns **403 Resource not accessible by integration**. So:

**Option A — you create the empty repo** at <https://github.com/new>: name `KnightGame`, **Private**,
no README, no .gitignore. Then:

```bash
cd path/to/unreal/project
git init -b main
git add -A
git commit -m "KnightGame: playable greybox combat core + Python assembly kit"
git remote add origin https://github.com/Str4hinj47/KnightGame.git
git push -u origin main
```

Or, with `gh` authorised locally, one command after `git init -b main && git add -A && git commit`:

```bash
gh repo create KnightGame --private --source=. --push
```

**Option B — reconnect GitHub in Arena** with repo-creation scope and I will create and push it.

You do not need a repo at all to play the thing: copy the folder to `C:\Dev\KnightGame` and open
`KnightGame.uproject`. Git starts paying for itself when you begin editing numbers in
`asset_manifest.json` and want to undo a change.

`.gitignore` is already correct: `Content/` is ignored **except** `Content/Python/`, so a Fab pack
you drop in later can never be committed by accident.

---

## Contents

```
project/
  KnightGame.uproject          UE 5.9; KnightCore + Python plugins enabled
  Source/                      empty game module (this is what makes it a C++ project)
  Plugins/KnightCore/          gameplay: stamina, 3-hit combo, arc hits, steering AI, boss, canvas HUD
  Content/Python/knightkit/    check / wire / discover / config / level / verify / smoke
  asset_manifest.json          every asset slot and every tuning number
  Config/                      GameMode, cheap renderer settings, legacy WASD/mouse/attack mappings
  docs/                        RUNBOOK (human + agent, start here) + troubleshooting
```

## Short version of the flow

1. Install **UE 5.9** and **VS 2022 17.14+** (C++ game workload, Windows SDK 10.0.22621+).
   Windows 10 must be **22H2** — check with `winver`.
2. Open `KnightGame.uproject`, let it rebuild the modules.
3. `File → New Level → Empty Level` → `Ctrl+S` → save as `/Game/Maps/Courtyard`.
4. Output Log → dropdown `Cmd` → **Python** → `kk()`.
5. Press Play. WASD, mouse, left click ×3, Space.

`verify` ends with `READY` or `NOT READY` and a bullet list. Trust the bullets. The full `kk()`
then ends with `smoke`: it starts Play In Editor for a few seconds and prints
`SMOKE TEST PASSED` or `SMOKE TEST FAILED: <reason>` — the pawn is a knight, it is possessed,
the guards have AI controllers, the HUD is there. That line arrives **after** the command
returns; watch the log for it.

Known risk, stated plainly: the C++ has never been compiled against a real engine install. M1
("it compiles") is the deadline. Everything else — the Python calls, the asset-path rules, the save
behaviour, the navmesh decision, the input classes — was checked against Epic's 5.9 documentation and
fixed where it disagreed. See the "What was verified" section of `project/README.md`.
