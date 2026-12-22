# Open Late — the arcade

A static site for the games we make: a floor with cabinets on it. Four pages, one stylesheet, two small scripts, no framework, no build step, no external requests.

```
portal/
  index.html        the floor: hero (headline + the first cabinet), the game list, what Open Late is
  games.html        everything playable, and the slot still in the workshop
  play.html         One More Run: the game in a cabinet (same-origin iframe), the control panel, about, screenshots
  about.html        the arcade, house rules, colophon
  style.css         all of it; the decisions are in DESIGN.md
  site.js           fullscreen for a cabinet, the screenshot viewer
  logo.svg          the lit sign (SVG paths from the Bungee outlines, so it renders without the font)
  logo-mark.svg     the coin with the moon (favicon, avatar); favicon-*.png / apple-touch-icon.png / icon-512.png / og.png from it
  fonts/            Bungee, Hanken Grotesk, IBM Plex Mono (latin woff2, self-hosted, SIL OFL — licences included)
  media/            game art for the site: thumb.jpg + thumb-portrait.jpg are the key art (node portal/tools/thumb.js — drawn from the game's
                     own sprites, posed like a poster), shot-*.jpg are screenshots for the game page
  serve.py          local server: / → portal/, /game/ → dist/desktop/ (or game/), clean URLs, no listings
  tools/            logo.py (logo from the font outlines), assets.js (favicons + social card)
```

## Run it

```bash
node tools/build.js desktop --no-zip   # once: the ad-free game build the cabinets embed (dist/desktop/)
python3 portal/serve.py 8080           # → http://localhost:8080/
node tests/portal_site.js              # every page whole, every path resolves, the embed is the ad-free build (also in npm test)
```

Without the build, `/game/` falls back to the `game/` sources, which run in dev mode (a debug toast on revive). Always build first for anything public.

## Deploy it

Any static host that can serve two folders from one origin:

- `/` → `portal/`
- `/game/` → `dist/desktop/` (run `npm run build` first)
- clean URLs (`/games` → `games.html`) are nice to have: Netlify, Vercel and GitHub Pages do this by default; otherwise rename the links to `.html`.

On Vercel, `vercel.json` would be `{ "rewrites": [{ "source": "/game/(.*)", "destination": "/game/$1" }] }` plus a build that copies `dist/desktop` into `portal/game` — or simply copy `dist/desktop/*` into `portal/game/` before uploading anywhere (that folder is git-ignored). Keep both folders on **one origin**: the game's save (`localStorage`) and fullscreen work inside the iframe only when it is same-origin.

## Add a cabinet

1. Put its web build somewhere the server can reach under `/game/<slug>/` (the build tool writes one folder per target).
2. Copy its art into `media/<slug>/` (JPEG, 1280 wide for shots, 1600 for the capsule, 900 for the portrait).
3. Add a row to the floor in `index.html` and `games.html` (copy the `cab-row` article; set the bezel image, title, tagline, description, facts, links).
4. Copy `play.html` to `play-<slug>.html` (or give the page a `?game=` switch), point the iframe at `/game/<slug>/index.html`, rewrite the copy, the control panel and the screenshots.
5. Update the "Cabinet 0N" numbers, the workshop slot and `node tests/portal_site.js`.

## The brand

Name, sign, coin, palette, type and the rules the site refuses are in `DESIGN.md`. Regenerate the logo after changing it: `python3 portal/tools/logo.py` (needs `pip install fonttools brotli`), then `node portal/tools/assets.js`.
