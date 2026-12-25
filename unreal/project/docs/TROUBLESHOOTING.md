# Troubleshooting

For the stage-by-stage procedure this belongs to — who runs what, in what order — see
[`RUNBOOK.md`](RUNBOOK.md). This file is the failure index for it.

Ordered by where you will hit it. Each entry is a symptom you can actually see, the cause, and the
fix. If the fix is not here, the error text plus the `[KK]` lines above it is what I need.

---

## 1. The project won't open or won't build

### "The following modules are missing or built with a different engine version"
Normal on a fresh clone. Click **Yes** to rebuild. Needs VS 2022 17.14+ with the C++ game workload
installed first, or the rebuild fails immediately.

### "Visual Studio 2022 is not installed" / "MSVC 14.38 or newer required"
UE 5.9 needs **VS 2022 version 17.14+** (minimum MSVC 14.38) and **Windows SDK 10.0.22621+**.
Open **Visual Studio Installer → Modify** and tick *Desktop development with C++* plus
*Game development with C++*, then **Update** VS itself — a 17.8 install cannot compile 5.9 no matter
which workloads are ticked.

### The engine installs but the editor refuses to launch
Run `winver`. UE 5.9 requires **Windows 10 22H2** (build 19045) or newer. Older 10 builds are below
the minimum. Either update Windows, or target UE 5.7 (change `EngineAssociation` in
`KnightGame.uproject`; untested by me).

### Editor dies at startup with a D3D12 / RHI error
Your GPU or driver is not happy with DX12. Add to `Config/DefaultEngine.ini`:

```ini
[/Script/WindowsTargetPlatform.WindowsTargetSettings]
DefaultGraphicsRHI=DefaultGraphicsRHI_DX11
```

or launch with `-dx11`. The project already has Lumen and virtual shadow maps off, so DX11 loses
very little here.

### Build fails with very long paths or "file in use"
The project is in `Documents` or OneDrive. Move it to `C:\Dev\KnightGame`. OneDrive syncs files
mid-compile and the resulting errors look like C++ mistakes.

---

## 2. Python won't find the scripts

### `ModuleNotFoundError: No module named 'assemble'`
The Python plugin is off, or you are in the wrong console. Check `Edit → Plugins → Python Editor
Script Plugin` is enabled and restart. Then, in the Output Log with the dropdown set to **Python**:

```python
import sys, unreal; sys.path.append(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()) + "Python")
import assemble; assemble.main(["check"])
```

`Content/Python` is added to `sys.path` automatically by the plugin — the line above is only
insurance.

### `kk` is not defined
`init_unreal.py` runs at editor start. If you enabled the Python plugin after the editor was already
running, restart the editor, or just use `import assemble; assemble.main()`.

### I edited a script and nothing changed
Python caches modules. `kk()` deletes the cached modules every call, so it always picks up new code.
`import assemble` used manually does not — restart the editor instead.

### An agent says the MCP Python tool is refused
Epic's Unreal MCP is locked down by Remote Control settings out of the box, and the Python library
is commonly among the refused calls. Do not widen the allow-list to work around it: use the Output
Log's **Python** console (`kk("verify")`) instead. Same result, no permission surface.

### Careful: the console dropdown
The Output Log has `Cmd` and `Python` modes. Typing Python into `Cmd` produces "unrecognized command".
This is the single most common 30-second confusion.

---

## 3. It ran, but nothing seems to have happened

### `KnightConfig is not exposed to Python` / `check` says MISSING
The plugin is enabled but its module never compiled — the editor opens fine because nothing requires
it at startup. Fix the compile first (Compile button, or close the editor and build in VS 2022), then
restart. The `check` step names the exact class it could not find.

### DataAssets exist, but every number is the engine default
This was a real bug in the first version of these scripts and is now fixed: `save_loaded_asset()`
returns True while writing nothing if the package was never marked dirty. Every edit now calls
`modify()` and saves with `only_if_is_dirty=False`. If you still see defaults, the scripts you are
running are the old ones — re-unpack `Content/Python/`.

### `level` reported success but the viewport is empty
The level had no name, so the automatic save was deliberately skipped (saving an untitled level pops
a modal dialog, which freezes a scripted session). `Ctrl+S`, save as `/Game/Maps/Courtyard`, then
`kk("level")` again.

### The `[KK]` log lines mean
Green/white = log (`unreal.log`), **yellow = warning** (something was degraded but the step
continued), **red = error** (a step failed; the last 6 traceback lines follow it).
`verify` ends with one line: `READY` or `NOT READY` plus a bullet list. Trust the bullets.

---

## 4. The smoke test

`kk("smoke")` (and the end of a full `kk()`) starts Play In Editor for a couple of seconds and
prints one of two lines **after** the command returns:

```
[KK] SMOKE TEST PASSED: ...
[KK] SMOKE TEST FAILED (2 problem(s)):   followed by  - reason  lines
```

### `the player pawn is a 'DefaultPawn', not a KnightCharacter`
`GlobalDefaultGameMode` is not pointing at KnightCore's GameMode — the editor is still using its
default pawn. Run `kk("wire")`, then **restart the editor** (Project Settings are read when the
editor starts the game mode; a running editor will not pick it up). `kk("check")` now reports this
before you ever press Play.

### `no player pawn was spawned`
The level has no `PlayerStart`, or the map that is open is not the configured default map.
`kk("level")` adds a `PlayerStart`; save the map and re-run.

### `no enemy has an AI controller, so they will stand still`
The knights exist but nothing is driving them. That means `KnightAIController` did not spawn — the
usual cause is a stale build of the plugin (the module compiled before the AI class existed). Close
the editor, rebuild, reopen.

### `no HUD`
`HUDClass` is not set on the GameMode. Same cause and same fix as above: stale module.

### No `SMOKE TEST` line ever appears
The verdict is produced by an editor tick callback, so it needs frames: if the editor is busy
compiling shaders it can take a minute, and if Play never started (no viewport focus, a modal
dialog open) the callback never fires. Press Play manually — the log tells the same story line by
line — and report that the automatic verdict did not arrive.

### `verify` says the mesh and the anim blueprint use different skeletons
The most expensive silent art bug in Unreal: both slots are filled, nothing errors, and the character
never animates. A mesh and an Anim Blueprint must be on the same `Skeleton` asset. Either pick art from
one pack, or retarget the animations onto your mesh's skeleton (M3 in `README.md`).

---

## 5. It plays, but feels broken

### No input at all in Play
Click inside the viewport first — PIE needs mouse focus. Then check `Config/DefaultInput.ini` really
has the `+AxisMappings`/`+ActionMappings` block, and that `Project Settings → Input → Default
Classes` shows `PlayerInput` / `InputComponent` (the `wire` step pins these so Enhanced Input cannot
own the keys).

### The level renders black
No lights. `kk("level")` adds a sun + skylight + atmosphere only when the level has none; if it
skipped, the level already had a light that is not working — check its *Mobility* is Movable.

### I am a grey cylinder
Correct. Greybox mode: no skeletal mesh is assigned yet, so the placeholder body is shown. Fill
`player.mesh` + `player.anim_class` in `asset_manifest.json`, run `kk("config")`.

### Enemies stand still / walk into walls
Enemies steer directly — there is no pathfinding, by design, because a script-created nav volume
never generates navigation. In a convex courtyard they will reach you. If they genuinely do not move
at all, check `verify` reported enemies > 0 and that `DA_Enemy` has `team=ENEMY`. If they walk into a
pillar and stop, that is the known trade-off; give the courtyard fewer obstacles or add a real nav
volume by hand later (drag it into the level, no script involved).

### Enemies never attack me
`DA_Enemy.team` must be `ENEMY` and `DA_Player.team` must be `PLAYER`. Damage never crosses team
lines, so if both are the same team, nothing fights anything. `verify` fails loudly on this.

### I die and nothing happens
You are disabled and the HUD says so. Press Stop then Play in PIE to restart — there is no
respawn flow yet. That is M2+ work.

### The first Play took minutes
Shader compilation. One-time per shader permutation; the project deliberately uses the cheap renderer
to keep this small. Later plays are fast.

---

## 6. Things that are missing on purpose

- **No animation assets.** Timer-driven combat, so no montages are required. Add them via the manifest.
- **No respawn / checkpoint / menus.** M6 work.
- **No pathfinding.** See above.
- **No UMG.** The HUD is canvas-drawn so it cannot break on a project with no UI content.
- **No save game, no inventory, no loot, no dialogue.** Deliberate: none of it makes the combat feel
  good, and the combat is what everything else hangs off.
