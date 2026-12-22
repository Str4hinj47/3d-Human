# Open Late — design brief

The identity is written down once so every page (and every future cabinet) pulls from the same decisions.
Sources are listed at the end; the rules below are applied, not quoted.

## Identity before layout

- **Universe:** a corner arcade after hours. Cabinet black, a lit marquee sign, amber bulbs, ticket paper, coin slots. The games are the cabinets; the site is the floor.
- **Skeleton:** a header with the lit sign; an asymmetric hero (headline left, the first cabinet right); a bulb strip between floors; the catalog as a floor list, not a card grid; a game page that is a cabinet (marquee plate, screen, control panel).
- **Palette:** ink `#0D0F16` (floor), panel `#141722`, paper `#F2EADB` (type on ink, and the flyer panels), marquee amber `#FFB224` (bulbs, the one action colour, always as a fill with ink text), muted `#A7ABC0`. No pure black or white, no gradients, no glow.
- **Type:** Bungee for the sign, headlines and the game titles (a signage face: that is literally its job). Hanken Grotesk for reading. IBM Plex Mono only where the text is a score, a time or a spec sheet.
- **The element that would make no sense anywhere else:** the bulb strip and the marquee plate. They are the arcade, drawn with two CSS radial gradients and nothing else.

## What this site refuses (and why)

| Tell | What we do instead |
|---|---|
| Centered hero, two buttons, three icon cards | Headline left, cabinet right; the catalog is a floor list with one lit cabinet and one honest empty slot |
| Status pills, decorative tags, `A · B · C` meta strings, slashes as separators | Plain sentences; specs live in a mono table because they are specs |
| Numbered sections and cards | Only real numbers: 10-minute nights, 14 heroes, 16 weapons, 3 bosses, 2 MB |
| Tiny uppercase label above a headline | Headlines stand on their own |
| Cream + terracotta, or near-black + one acid green | Ink + marquee amber + ticket paper, a sign-painter palette from the arcade, with the bulb strip doing the accent work |
| Inter, Roboto, system stack, Space Grotesk, Instrument Serif | Bungee / Hanken Grotesk / IBM Plex Mono, self-hosted (OFL) |
| `rounded-2xl shadow-lg` on everything, glass, icon-in-a-rounded-square | Sharp corners, 2 px lines, hard offset shadows on buttons only, bezels around screens |
| Emoji as icons | Three inline SVG glyphs (arrow, expand, keyboard), nothing else |
| Vague marketing copy | Specific copy from the game's real content |
| Fade-up on every section, bounce easing, animation that ignores `prefers-reduced-motion` | One motion: the bulb chase on the strip; it stops under reduced motion |
| Every card lifts on hover | Only buttons move (press), images get a 2 px bezel highlight |

## Layout rules

- Max content width 1200 px; 24 px gutters on phones, 48 px on desktop. Hero is a 7/5 split, the game page is a 7/5 split (cabinet + control panel), the catalog rows are 1fr / 2fr / 1fr / auto.
- Type scale: h1 `clamp(40px, 6.4vw, 92px)` Bungee, line-height 0.95; h2 `clamp(26px, 3.4vw, 44px)`; body 17 px / 1.6; small 14 px; mono 13–14 px.
- Buttons: amber fill, ink text, Hanken 600, 2 px ink border, hard shadow `4px 4px 0 var(--paper)`; hover moves 1 px, active presses in.
- Screens: `.bezel` = 10 px ink padding, 2 px line, 1 px amber inner hairline. Game art is never cropped by rounded corners.
- Focus: 3 px amber outline offset 3 px on everything; skip link; landmarks; alt text on every image.

## Key art (the thumbnails)

A thumbnail is a poster, never a screenshot with a logo dropped on it. `tools/thumb.js` draws it from the game's own sprite code, posed by hand: the brand coin hanging low as a moon, the boss in front of it, the hero in front of him with his weapons up, the court along the floor line, the title in the sign's type (Bungee, amber), the tagline in Plex Mono, the Open Late plate and a bulb strip along the top. Landscape 1600×900 for the hero and the phone rows, portrait 900×1200 for the cabinet-shaped rows on desktop, a clean landscape (no plate, no strip) where the site already frames it. Backgrounds stay ink and panel: the only colours that glow are the game's.

Phones: the hero shows the portrait poster, floor rows go landscape (full width), the live cabinet is a tall portrait screen (`min(72vh, 560px)`) because iPhone has no fullscreen for an iframe, buttons run full width, gutters respect the notch (`env(safe-area-inset-*)`), and nothing relies on hover.

## Sources consulted

- [funboy322/avoid-ai-design](https://github.com/funboy322/avoid-ai-design): the "second-order defaults" (cream + terracotta, near-black + one acid accent, all-caps mono chrome, decorative 01/02/03), the catalog of tells, "start from the product, not from a style".
- [scillapinheiro/design-without-ai-look](https://github.com/scillapinheiro/design-without-ai-look): identity before layout (universe, skeleton, palette, type, the element that would make no sense elsewhere), the habits table, the final review (blur test, logo test).
- [referodesign/refero_skill — anti-ai-slop.md](https://github.com/referodesign/refero_skill/blob/master/skills/refero-design/references/anti-ai-slop.md): no cards by default, no side accent stripes, no emoji, synthesis means choosing not averaging, the editorial test.
- [mheers/opencode-sandbox — frontend-design skill](https://github.com/mheers/opencode-sandbox/blob/main/skills/frontend-design/SKILL.md): pick one direction and commit; fluid type; transform/opacity motion only.
- [fluyeporlaweb/awesome-design-stack](https://github.com/fluyeporlaweb/awesome-design-stack): galleries to compare against after the build (Land-book, Lapa Ninja, Brutalist Websites).
