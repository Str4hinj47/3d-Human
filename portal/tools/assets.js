// Brand raster files for the portal: favicons (from logo-mark.svg) and the social card (logo.svg + the first cabinet).
//   node portal/tools/assets.js   (uses the repo's @napi-rs/canvas; SVG decoding is Skia's)
const fs = require("fs"), path = require("path");
const { Canvas, loadImage } = require(require.resolve("@napi-rs/canvas", { paths: [path.join(__dirname, "..", "..")] }));
const P = path.join(__dirname, "..");
const { GlobalFonts } = require(require.resolve("@napi-rs/canvas", { paths: [path.join(__dirname, "..", "..")] }));
for (const [fam, file] of [["Hanken Grotesk", "hanken-grotesk-latin-600-normal.woff2"], ["IBM Plex Mono", "ibm-plex-mono-latin-500-normal.woff2"]]) GlobalFonts.registerFromPath(path.join(P, "fonts", file), fam); // the card uses the same faces as the site
(async () => {
  const mark = await loadImage(fs.readFileSync(path.join(P, "logo-mark.svg")));
  for (const [name, size] of [["favicon-32.png", 32], ["favicon-192.png", 192], ["apple-touch-icon.png", 180], ["icon-512.png", 512]]) {
    const c = new Canvas(size, size); c.getContext("2d").drawImage(mark, 0, 0, size, size); fs.writeFileSync(path.join(P, name), c.toBuffer("image/png"));
  }
  // 1200×630 social card: the sign, the promise, and the first cabinet's key art
  const W = 1200, H = 630, c = new Canvas(W, H), x = c.getContext("2d");
  x.fillStyle = "#0D0F16"; x.fillRect(0, 0, W, H);
  const sign = await loadImage(fs.readFileSync(path.join(P, "logo.svg"))); x.drawImage(sign, 60, 56, 560, 220);
  const wrap = (text, font, color, px, py, maxW, lh) => { x.font = font; x.fillStyle = color; let line = "", yy = py; for (const w of text.split(" ")) { const t = line ? line + " " + w : w; if (x.measureText(t).width > maxW && line) { x.fillText(line, px, yy); line = w; yy += lh; } else line = t; } x.fillText(line, px, yy); return yy; };
  wrap("Browser games for people who should be asleep.", "600 34px 'Hanken Grotesk', 'DejaVu Sans', sans-serif", "#F2EADB", 64, 346, 560, 44);
  x.font = "500 20px 'IBM Plex Mono', 'DejaVu Sans Mono', monospace"; x.fillStyle = "#A7ABC0"; x.fillText("First cabinet: One More Run. Survive until dawn.", 64, 452);
  const cap = await loadImage(fs.readFileSync(path.join(P, "media", "one-more-run", "thumb-clean.jpg")));
  const cw = 500, ch = 281, cx = W - cw - 60, cy = 150;
  x.fillStyle = "#08090E"; x.fillRect(cx - 10, cy - 10, cw + 20, ch + 20); x.strokeStyle = "#2A2F42"; x.lineWidth = 2; x.strokeRect(cx - 10, cy - 10, cw + 20, ch + 20);
  x.drawImage(cap, cx, cy, cw, ch);
  for (let i = 0; i < 40; i++) { const on = i % 2 === 0; x.fillStyle = on ? "#FFB224" : "#3A4058"; x.beginPath(); x.arc(64 + i * 28, 560, on ? 4 : 3, 0, Math.PI * 2); x.fill(); } // the strip
  fs.writeFileSync(path.join(P, "og.png"), c.toBuffer("image/png"));
  console.log("favicons + og.png written");
})();
