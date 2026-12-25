# 3d-Human × Humanoit — integration notes

This repo is a working copy of **Humanoit** (open-source 3D character editor:
body/face sculpting, strand hair grooming, garment design and animation, built
with Three.js + Vite + React). This file is the only fork-specific guide; the
rest of the tree is upstream code, kept as close to upstream as possible so it
stays easy to update.

## Provenance

| | |
|---|---|
| Upstream | <https://github.com/azakhary/humanoit> (`azakhary/humanoit`) |
| Imported at | commit `31ebd492d41543327421d4ff33850549b15a675b` (2026-12-24) |
| Code licence | MIT — see [`LICENSE`](LICENSE), [`LICENSES.md`](LICENSES.md), [`AUTHORS`](AUTHORS) |
| Editor stack | Node ≥ 22.12, Vite 7, Three.js 0.181, React 19 (`package.json`) |

To keep receiving upstream fixes, add the upstream remote and merge:

```sh
git remote add upstream https://github.com/azakhary/humanoit.git
git fetch upstream
git merge upstream/main   # resolve, then run the checks below
npm run licenses:check
npm run packages:audit -- --source-only
npm run test:public
```

## Code is in Git. Character assets are not.

This is upstream's design, not an omission:

- The **editor code** (MIT) is in this repo.
- The **character data** (~83 MB: MetaHuman-derived model files and materials)
  is *not* redistributable through Git. `npm run setup:local` downloads it —
  after you review and accept Epic's publisher terms — from `humanoit.dev`
  into a private directory **outside** this checkout (`~/Humanoit` by default,
  or your `HUMANOIT_PREVIEW_HOME` in the git-ignored `.env.local`), verifies
  SHA-256/size for every file, and writes `.env.local`.
- Optional extra packages (cloth solver, libraries, Companion native tools)
  likewise install into that private directory via Settings → Integrations →
  Packages. See [`docs/local-setup.md`](docs/local-setup.md),
  [`docs/packages.md`](docs/packages.md) and [`docs/companion.md`](docs/companion.md).
- `.gitignore` already excludes `.env.*`, `node_modules/`, `output/`,
  `*.humanoit` projects, model files (`*.glb`, `*.fbx`, `*.bin`, …) and the
  asset directories. `npm run packages:audit -- --source-only` double-checks
  that no restricted asset sneaks into a commit — run it before committing.

## Running it

### Full editor (your own machine — this is the real thing)

```sh
npm ci
npm run setup:local   # asks for a folder outside the repo, shows Epic terms,
                      # downloads ~83 MB, checks hashes, writes .env.local
npm run dev           # http://localhost:5848 — choose "New Project" (Petite)
```

Desktop Chrome/Edge recommended. Editor guide: [`docs/editor.md`](docs/editor.md).
Exports: GLB and OBJ from **Save and Export**.

#### Windows (PowerShell 5.1 note)

The built-in Windows PowerShell does **not** understand `&&` (that's
bash/cmd.exe syntax) — you will get
`The token '&&' is not a valid statement separator in this version`.
Either press Enter after each command on its own line, or just
**double-click [`run-local.cmd`](run-local.cmd)** in the project folder:
it runs `npm ci`, `npm run setup:local` and `npm run dev` in order and
checks for Node.js 22.12+ first. [`setup-windows.ps1`](setup-windows.ps1)
does the same from PowerShell (if Windows blocks the downloaded script:
`powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1`).
During setup, press Enter for the default folder (outside this checkout),
review the Epic terms, then type `I agree`. When the editor says it is
ready, open <http://localhost:5848/> in desktop Chrome or Edge and choose
**New Project**.

### Editor shell only (no assets — CI, sandboxes, quick UI check)

```sh
npm run dev:shell     # vite --mode web --host 0.0.0.0 --port 5848
```

This serves the Vite dev server in `web` mode without the private character
pack. The welcome screen and editor chrome load and you can explore the UI
(templates, panels, licenses), but creating a character will fail to load the
model files (`/character/…` → 404) until the pack above is installed. That's
expected: same behaviour as the hosted build with no assets attached.

A fork-only explainer page lives at [`preview.html`](preview.html)
(`/preview.html` while the dev server runs): it links the hosted editor,
the local-setup commands and the shell, so a preview in a restricted
environment still leads somewhere useful.

### Production build

```sh
npm run build:web
```

Note: the full web build is memory-hungry (it OOMs at Node's default ~2 GB
heap on small machines). On a constrained box use
`NODE_OPTIONS=--max-old-space-size=4096 npm run build:web`; upstream CI uses
Node 24 on a larger runner. The dev server (`dev:shell` / `dev`) does not
need this.

## What this fork changed vs. upstream (deliberately tiny)

1. `README.md` — a banner at the top pointing here; upstream README below it
   is verbatim.
2. `package.json` — added `"engines": {"node": ">=22.12"}` (already upstream's
   documented requirement) and a `dev:shell` script (`scripts/dev-shell.mjs`).
3. `vite.config.js` — opt-in `HUMANOIT_DEV_ALLOWED_HOSTS` for Vite's
   `server.allowedHosts`, unset by default. Only `dev:shell` sets it, so the
   modes that serve the private pack keep Vite's localhost host check (and
   their own Host/Origin/peer checks in `localModelOnly`).
4. `preview.html` — new fork-only landing page (not an editor entry).
5. `env.example` — documents the env vars. (No leading dot: upstream's
   package audit forbids every `.env*` path, `.env.example` included, so the
   template is named `env.example` — copy it to `.env.local` and fill it in.)
6. This file (`INTEGRATION.md`).
7. `run-local.cmd` / `setup-windows.ps1` — Windows starters (PowerShell 5.1
   has no `&&`; the `.cmd` is double-clickable).
8. `src/content/body-presets.js` — Evan's default groom is thicker and
   matter (`width:180, gloss:10, frizz:0, clump:4` vs the generic side-part
   132/28/2/8), which avoids the thin, wet-strand look at close zoom. Only
   affects newly opened Evan projects; existing projects keep their saved
   hair settings (adjust them in Hair → Edit hairstyle).

Everything else — `src/`, `services/`, `scripts/`, `companion/`, `deploy/`,
`tests/`, `docs/`, `public/` (thumbs/licences included) — is upstream at the
commit above. If you customise, prefer new files and small, well-isolated
edits so merging `upstream/main` stays painless.

## Environment variables

See [`env.example`](env.example). The important ones:

- `HUMANOIT_PREVIEW_HOME` — private asset directory prepared by
  `npm run setup:local` (stored in git-ignored `.env.local`).
- `HUMANOIT_DEV_ALLOWED_HOSTS` — opt-in Vite `allowedHosts` for proxied dev
  previews (`dev:shell` sets it; leave unset for the private-asset modes).
- `HUMANOIT_HOME` — root for Companion/projects on a full local install.
- `HUMANOIT_WEB_HOST`, `PORT` — host/port for the production static server
  in `deploy/web.mjs` (defaults `127.0.0.1:5850`).

## Environment caveat (why the hosted editor is linked, not embedded)

Some hosted sandboxes (including Arena Agent Mode) can only reach
`github.com` / `registry.npmjs.org` / `pypi.org` from the server side, so
`setup:local` cannot download the character pack there — `humanoit.dev`
is unreachable from the sandbox, even though the same commands work fine on
a normal machine and in your browser. For a zero-setup full editor, use the
hosted <https://humanoit.dev/>; for owned/customised copies, run locally as
above. Do not vendor the downloaded assets into Git to work around this —
their terms forbid it (see `LICENSES.md` / `docs/packages.md`).
