# Submitting *One More Run* — Poki + Epic Games Store

Everything the two stores need, in one place: the builds, the store assets, the copy, the checklists, and what only
you can do (accounts, agreements, fees, uploads). Read the short version first.

> **Short version**
> 1. `npm test` → all green (incl. `tests/portal_build.js` and `tests/desktop_shell.js`), then `npm run build` and `npm run store`.
> 2. **Poki** — upload `dist/one-more-run-poki.zip` (or the `dist/poki/` folder) in the Poki Inspector, add
>    `store/poki-thumbnail-1080.png` + `store/poki-animated-thumbnail-1080.mp4`, paste the copy from §5, request review.
> 3. **Epic** — there is no HTML5 upload path. Build the Windows app from `desktop/` (Electron wrapper around the same game,
>    §4), upload it with BuildPatchTool, add the `store/epic-*` images and the §5 copy, submit for review ($100/product fee).
> The game code is ready for both; nothing in here changes gameplay.

---

## 1. What is in the repo for this

| Path | What it is |
|---|---|
| `tools/build.js` | Builds the game for a target: `node tools/build.js [poki\|crazygames\|desktop\|web]` → `dist/<target>/` + `dist/one-more-run-<target>.zip` (minified JS/CSS, the portal SDK `<script>` first in `<head>`, build flags, no `?v=` cache-busters, data: favicon, both audio formats). The desktop target is also copied to `desktop/app/`. |
| `tools/storeart.js` | Renders every store image with the game's own renderer (`npm run store`) → `store/`. Real frames of real runs, not mock-ups. |
| `tests/portal_build.js` | Builds all four targets, boots each one in a DOM with a fake Poki / CrazyGames SDK and plays it: SDK event order, ad breaks, rewarded ads, the input lock during ads, `?unlock=all` blocked on release builds, size budget, no external URLs. |
| `tests/desktop_shell.js` | Runs the Electron shell against a mock `electron` module: the `app://` scheme, sandboxing, navigation lock, fullscreen, crash reload, missing-build guard. |
| `desktop/` | The Electron wrapper for stores that need a native app (Epic): `main.js`, `package.json`, `icon.ico`, `README.md`; the game itself is `desktop/app/` (built, git-ignored). |
| `store/` | The generated store assets (git-ignored; regenerate any time with `npm run store`). |
| `dist/` | The generated builds (git-ignored). |

### Build targets — what changes per target

| Target | `OMR_BUILD` | SDK | Ads | Revive / ×2 coins | Debug cheats |
|---|---|---|---|---|---|
| `poki` | `{portal:"poki"}` | Poki SDK v2 (`game-cdn.poki.com/scripts/v2/poki-sdk.js`) | midgame on resume / "one more run"; **rewarded** on Revive and ×2 | only after a completed rewarded break | off |
| `crazygames` | `{portal:"crazygames"}` | CrazyGames SDK v3 | same, via `requestAd` | same | off |
| `desktop` | `{portal:null, desktop:true}` | none | none | **free** revive (no ad UI, no "watch an ad" notes) | off |
| `web` | `{portal:"none"}` | none | none | nothing — the buttons say an ad is required and no SDK exists, so the release web build grants no ad rewards (an ad blocker must never pay out) | off |

Rules that apply to every release build (`CONFIG.DEV === false`): `?unlock=all` and the preview-host unlock do nothing;
`OMR.VERSION` is `1.0.0`. The source in `game/` stays a normal no-build project (`python3 serve.py 8080`), with the
portal detected at runtime as before.

### Sizes (measured by `tests/portal_build.js`, budget < 2 MB initial / < 6 MB total)

initial HTML+CSS+JS ≈ **0.41 MB**, audio 1.08 MB per format (ogg + mp3), folder ≈ 2.37 MB, zip ≈ **1.96 MB**.
Poki's guidance is ~5 MB typical / 8 MB max — well inside.

---

## 2. Poki — compliance checklist

Source: <https://sdk.poki.com/new-requirements.html>, <https://developers.poki.com/guide/sdk-html5>, <https://developers.poki.com/guide/requirements-quality>.

| Requirement | Status | Where |
|---|---|---|
| SDK v2 `<script>` in `<head>`, `PokiSDK.init()` before use, load the game even if init fails | ✔ | injected by `tools/build.js`; `game/js/sdk.js` |
| `gameLoadingFinished()` when loading ends | ✔ | `main.js` → `SDK.loadingStop()` after audio unlock |
| `gameplayStart()` on first input / unpause, `gameplayStop()` on every interruption, never twice in a row | ✔ | `sdk.js` dedupes; verified in `tests/portal_build.js` |
| `commercialBreak()` before every `gameplayStart()` when the player shows intent (resume, "one more run"); no SDK events during an ad; **no internal ad timer** | ✔ | `ui.js` `resumeFlow` / `startRunFlow`; there is no timer anywhere |
| `rewardedBreak({size})` for Revive and ×2 coins; one video per reward; the reward is granted only on `true` | ✔ | `ui.js` `_rewarded(size)` |
| Audio muted + keyboard/touch input locked during ads | ✔ | `audio.js` `suspendForAd()/resumeFromAd()`, `SDK.adBusy` gates `input.js` and the UI flows |
| 16:9 canvas that scales to 640×360 / 836×470 / 1031×580 (and any size), viewport never scrolls the parent page | ✔ | `render.js` `resize()`, `css overflow:hidden`, `touch-action:none`, safe-area insets |
| Esc **or** Space pauses on desktop | ✔ | `input.js`: `P`, `Space`, `Escape` (Esc is left to CrazyGames' own overlay there) |
| Touch controls appear automatically on tablets/phones | ✔ | `input.js` virtual joystick |
| Incognito-safe `localStorage` (no crash when storage is blocked) | ✔ | `save.js` wraps every read/write in try/catch |
| Save system present (progress is kept between sessions) | ✔ | `save.js` (coins, heroes, upgrades, daily streak, achievements) |
| No external requests (fonts, CDNs, analytics) | ✔ | system fonts only; the build throws on any `http(s)://` URL except the portal SDK's |
| No splash screens, no outgoing links, no Google/Facebook/email login, no profanity/user names | ✔ | n/a — single-player, no names |
| Poki-only monetization: no in-game purchases / IAP UI, no dual currency, no ad-blocker messaging, playable with an ad blocker | ✔ | coins are earned in-game only; an ad blocker simply means no revive |
| Static thumbnail **and** animated thumbnail | ✔ | `store/poki-thumbnail-1080.png`, `store/poki-animated-thumbnail-1080.mp4` (§3) |
| Clean build, initial download < 8 MB | ✔ | 1.96 MB zip, no source maps, no debug code |

---

## 3. Poki — assets

| File | Spec (Poki) | How it was made |
|---|---|---|
| `store/poki-thumbnail-1080.png` | full-bleed **1:1 square ≥ 628×628**, no borders/padding/letterboxing (Poki rounds the corners), **no text**, the main character (the Rookie — the default skin) in a dynamic pose, one clear foreground action, simple background, legible at small tile sizes, contrast with the playground background `#83FFE7` | the game's own renderer at 5.4× zoom: the Rookie mid-swing, the slime taking the hit, parked enemies around him. The dark navy arena contrasts with the mint page; the hero is a quarter of the tile. |
| `store/poki-animated-thumbnail-1080.mp4` | **1080×1080+**, **50 fps+**, **4–6 s**, muted `.mp4` ≤ 100 MB, 2–3 scenes × 1–2 s, starts from the static artwork, action centred (the square crop trims the edges), no cursor, non-essential UI hidden | three live scenes at 50 fps: 0–2 s the thumbnail's cut, 2–3.5 s the Stormcaller's lightning, 3.5–5 s the Reaper's raised dead vs the Slime King. 4.9 MB, H.264 yuv420p, faststart. No HUD (the HUD is DOM, not in the canvas). |

Regenerate: `npm run store` (the mp4 needs an ffmpeg binary: `FFMPEG=/path/to/ffmpeg npm run store`, e.g. `pip install imageio-ffmpeg` and point `FFMPEG` at its binary). Poki may decide on fullscreen case by case — do not add a fullscreen button for Poki.

---

## 4. Epic Games Store — the native-build reality

**Epic has no HTML5 upload path.** The store distributes native Windows (and macOS) applications: a launcher executable
plus content, uploaded as a build. A pure web build cannot be submitted. Two ways to get there:

**A. The included Electron wrapper (`desktop/`)** — recommended; it is in this repo and tested.

- `desktop/main.js` opens the built game (`desktop/app/`, produced by `node tools/build.js desktop`) in one sandboxed
  `BrowserWindow` over a private `app://one-more-run/` scheme, so `fetch()` (the audio samples) and `localStorage` (the save)
  behave exactly as on a website. No Node in the page, no network, no menu bar, no new windows, no external navigation;
  F11 / Alt+Enter toggles fullscreen; a crashed renderer reloads; a second instance focuses the first.
- The desktop target has **no ads and no SDK**: the revive is free, the "watch an ad" notes are gone, debug cheats are off.
- Build (Windows 10/11, 64-bit, needs Node 18+):

  ```bash
  node tools/build.js desktop          # at the repo root → desktop/app/ (+ dist/desktop/)
  cd desktop && npm install            # electron + electron-builder
  npm start                            # run it once and play: title → run → pause (P) → die → revive → quit
  npm run dist:win                     # → desktop/release/win-unpacked/  (the folder to upload; launch "One More Run.exe")
  npm run dist:mac                     # (on a Mac) → desktop/release/One More Run-<version>-mac.zip — sign + notarise first
  ```

  Before uploading, edit `desktop/package.json`: `appId`, `author`, `copyright`, and the product name if you trade under a studio name.
- macOS: `npm run dist:mac` on a Mac, with a Developer ID; Epic lists macOS as a separate platform — ship Windows first.

**B. A wrapping service** (e.g. Deskifier's "Web game → Epic Games Store"): they wrap the HTML5 build into Windows + macOS
apps and upload with BuildPatchTool for you. Reviews studios before onboarding — start early if you go this way. You can
give them `dist/desktop/` (the same ad-free build the Electron shell uses).

Either way, the rest of this section applies.

### 4.1 Before you can submit (one-time, in <https://dev.epicgames.com>)

1. An Epic account, 18+, with **two-factor authentication** enabled.
2. Create an **organization** (company or individual) and complete its tax forms (W-9 / W-8BEN) and bank details.
3. Sign the **Epic Games Store Distribution Agreement**.
4. Create the **product**: name *One More Run*, a namespace, a primary platform **Windows** (macOS is added as a second platform later).
5. Pay the **submission fee — $100 per product** (recouped against your first $1,000 of revenue). Verify the current figure in the portal.
6. Fill the **IARC rating questionnaire** (§6 has the honest answers). The storefront shows the resulting rating per country.

### 4.2 The build upload

Epic ingests builds through **BuildPatchTool** (ships with the Epic Games Launcher / Unreal Engine installs; see Epic's
"BuildPatchTool" page for the current download and syntax). The flow is: *stage* the build locally → a folder of
manifests + chunk files → upload it to the product's **Builds** page → it becomes the **Stage** build that the review plays.

```
BuildPatchTool.exe -Mode=StageBuild ^
  -BuildRoot="C:\path\to\desktop\release\win-unpacked" ^
  -CloudDir="C:\path\to\output" -BuildVersion="1.0.0" ^
  -AppLaunch="One More Run.exe" -AppArgs="" -Platform=Windows
```

Then upload the contents of `-CloudDir` on the product's build page (the portal's upload tool), mark it as the test
build, and run Epic's launch test. Review typically takes a few business days after a complete submission.

### 4.3 Store assets (all generated in `store/`)

| File | Spec (Epic Storefront Media Guide) | Notes |
|---|---|---|
| `epic-logo-960x540.png` | **product logo 960×540 PNG, ≤ 1 MB**, transparent | the title screen's logo ("ONE MORE" / "RUN" with the gold R / "SURVIVE UNTIL DAWN"). 73 KB. |
| `epic-capsule-2560x1440.png` | **offer image 2560×1440** | key art + logo. The Knight vs the Slime King. |
| `epic-capsule-1200x1600.png` | **offer image 1200×1600** (portrait) | the Reaper swarmed + logo. |
| `epic-keyart-2560x1440.png`, `epic-portrait-1200x1600.png` | the raw key art (no logo) | upload where the portal asks for "Key Art" without a logo. |
| `epic-screenshot-1…7-*.png` | **media carousel images 1920×1080, ≤ 4 MB each**; ≥ 5 recommended, a video recommended | 7 real frames: the opening, a full build, the boss, the Stormcaller, the Sunpriest, the Warden, the Reaper. All under 1.1 MB. |
| *(not generated)* carousel **video** | 1920×1080 MP4, 30/60 fps, ≤ 300 MB | record 30–60 s of the desktop build with OBS (or any capture) — gameplay only, no ratings/logos of other stores. A 6 s loop (≤ 5 MB) is also used for featuring requests. |
| *(optional)* featured-asset key art | 1920×1080 with the **left third free** for text, 350 px transparent logo, 1200×1600 JPG | only needed when Epic asks for featured artwork; compose it from `epic-keyart` with the action pushed right. |

---

## 5. Store copy (paste into both portals)

**Title:** One More Run
**Tagline:** Survive until dawn. You won't. Try anyway.

**Short description (Poki "description", Epic "short description"):**
> A 10-minute roguelite survivor-like: you only move, your weapons fight. Level up mid-run, evolve your build, unlock 14 heroes, survive until dawn — then go one more run.

**Long description (Epic "About", Poki "about the game"):**
> The night is ten minutes long. Slimes, skeletons, bats and worse pour in from every edge; you cannot attack — you only steer.
> Your weapons swing, shoot, orbit and strike on their own. Every level-up offers three cards: a new weapon, a passive,
> or an evolution of something you already carry. Build a storm of blades and lightning, or a quiet wall of shields and
> thorns. Three bosses stand between you and the sunrise.
>
> - **16 weapons**, each with an evolution (Sword → Bladesaw, Bolt → Storm, Royal Brood, Raise Dead, Bulwark…), 8 passives.
> - **14 heroes** with their own starting weapon, look and twist — the Knight, the Pyromancer, the Stormcaller, the Reaper
>   who raises the dead… unlocked with coins you earn in-game, never bought.
> - **Three bosses** at 3, 6 and 9 minutes; dawn at 10:00 — then endless mode for the brave.
> - **A Daily Run** with a fixed seed: the same night for everyone, with streaks.
> - **Permanent upgrades** between runs, 14 achievements, a codex, and a results screen that always has one more goal.
> - Runs adapt to you: an engagement director reads how you play and breathes with you — lulls, peaks, near-misses.
> - Keyboard, mouse and touch (virtual joystick); auto-pauses when you leave the tab; progress saved locally.
> - No accounts, no tracking, no network play; in-game coins only.

**Controls (Poki "controls", Epic "controls"):**
> Move: WASD / arrow keys, or drag anywhere on touch. Pause: P / Space / Esc. Pick a level-up card: 1 / 2 / 3 or click.
> Fullscreen (desktop build): F11 or Alt+Enter.

**Category / tags:** Action · Survival · Roguelite · Arcade · Pixel/2D · Single-player · Touch-friendly.
**Languages:** English (the game is English-only; do not list others).
**Age rating (IARC / Poki questionnaire):** cartoon fantasy violence (slimes, skeletons, ghosts hit by swords and magic — no
blood, no gore, no realistic violence), no sexual content, no language, no gambling with real money, no user interaction,
no in-app purchases in the desktop build; the web build shows portal ads (rewarded video) — answer "yes" to "contains ads".
**System requirements (Epic, Windows):** Windows 10 64-bit or newer; 4 GB RAM; DirectX 11 graphics; 600 MB free space; no internet connection required to play.

---

## 6. Poki — step by step

1. <https://developers.poki.com> → sign in (or create a developer account and your studio page).
2. **Add a game** → *One More Run* → fill the game page: the §5 copy, category *Action*, the controls, the language.
3. Open the **Inspector** for the game and upload **`dist/one-more-run-poki.zip`** (or drag the `dist/poki/` folder).
   `index.html` must sit at the root — it does. The Inspector runs the game inside the Poki page and checks the SDK
   events (`gameLoadingFinished`, `gameplayStart/Stop`, `commercialBreak`, `rewardedBreak`), the size and console errors.
4. Play it there once: title → run (watch the Inspector log for `gameplayStart`) → pause → resume (a `commercialBreak`
   is requested — the Inspector simulates it) → die → *Revive* (a rewarded break is requested) → "One more run"
   (a `commercialBreak` is requested before the next `gameplayStart`).
5. Upload the **thumbnail** (`store/poki-thumbnail-1080.png`) and the **animated thumbnail**
   (`store/poki-animated-thumbnail-1080.mp4`) on the game page.
6. **Request review**. Poki's team plays it on desktop and mobile and answers with feedback (SDK compliance, gameplay,
   thumbnail). Fix, re-upload, re-request.
7. After the review: the **Web Fit Test** — the game goes live to a slice of Poki's traffic for data (D1 retention, play
   time). Do not change the thumbnail during a running Web Fit Test. Global release follows.

---

## 7. Epic Games Store — step by step

1. §4.1 (account → organization → agreement → product → fee).
2. Build the Windows app: §4.2 commands → `desktop/release/win-unpacked/`. Play it once: title → run → pause → die → revive (free) → quit. Check the taskbar icon and the window title.
3. Stage + upload the build (§4.2); set the launch command to `One More Run.exe` with no arguments; run Epic's launch test.
4. Product page → **Media**: upload the logo, the two offer images, the 7 screenshots (and the trailer once recorded), the About text.
5. **Requirements**: IARC questionnaire (§5), supported languages (English), system requirements (§5), release date
   (your target date — Epic reviews complete submissions in a few business days), price (free or paid; your call),
   **achievements**: Epic's requirements overview exempts web-based/HTML products from the EOS achievements rule; an
   Electron-wrapped web game is a grey area — ask Epic's developer support before building an EOS integration. No
   multiplayer, so no crossplay requirement; no user accounts, so no in-product terms to link.
6. Submit for review. After approval, the product is **Live** on the date you set; macOS as a second platform later.

---

## 8. What only you can do (the list)

- [ ] Poki developer account + studio page; upload the zip; thumbnails; review request; Web Fit Test.
- [ ] Epic organization, tax/bank, Distribution Agreement, the $100 product fee, the IARC questionnaire.
- [ ] Windows machine (or CI) to run `npm run dist:win` and BuildPatchTool; a capture of the 30–60 s trailer.
- [ ] Edit `desktop/package.json` (`appId`, `author`, `copyright`) before the first Windows build.
- [ ] Optional: a Deskifier-type service instead of your own Windows build; a macOS build on a Mac with a Developer ID.
- [ ] Decide the Epic price (free vs paid) and the release date.

## 9. Rebuilding after a game change

```bash
npm test          # sim, data, DOM flows, pixels, audio, portal builds (Poki/CrazyGames events), desktop shell
npm run build     # → dist/ for all four targets (+ zips, + desktop/app/)
npm run store     # → store/ images (FFMPEG=… for the animated thumbnail)
```
Bump `OMR.VERSION` in `game/js/config.js` and the `?v=` in `game/index.html` when you ship, so Poki's review and
Epic's build numbers move with the content. Nothing else in this document depends on code changes.
