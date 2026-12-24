#!/usr/bin/env python3
"""Generate EMBERFALL open-world data: heightfield, layout, terrain textures.

Outputs (into assets/world/):
  heightmap.bin         float32 LE, GRID x GRID row-major (iz*GRID+ix, iz -> +z)
  layout.json           world constants shared with scripts/world.gd
  heightmap_preview.png grayscale overview (docs/QA)
  terrain_<name>_albedo.jpg / _normal.png   tileable 512px PBR detail sets
  noise.png             RGBA periodic-noise texture for shaders
  grass_blade.png       alpha blade-cluster texture for grass cards

The heightfield is pure value-noise fBm (numpy + PIL bicubic upsampling) with
a ridged mountain ring, a boss knoll, flattened POI pads and bench-cut paths.
"""

import json
import os

import numpy as np
from PIL import Image, ImageDraw

GRID = 257
SIZE = 1200.0
STEP = SIZE / (GRID - 1)
SEED = 20261224
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "world")

# name, x, z, pad radius  (keep in sync with scripts/main.gd CAMPS)
POIS = [
    ("village", 0.0, 0.0, 46.0),
    ("camp1", 52.0, -64.0, 20.0),
    ("camp2", -132.0, 88.0, 24.0),
    ("boss", 172.0, -232.0, 34.0),
]
PATHS = [(0.0, 0.0, 52.0, -64.0), (0.0, 0.0, -132.0, 88.0),
         (0.0, 0.0, 172.0, -176.0)]  # castle path ends at the drawbridge head


def vnoise(res, rng, size=GRID):
    small = (rng.random((res, res)) * 255).astype(np.uint8)
    im = Image.fromarray(small).resize((size, size), Image.BICUBIC)
    return np.asarray(im).astype(np.float32) / 255.0


def fbm(rng, layers=((6, 0.50), (12, 0.25), (24, 0.14), (48, 0.07), (96, 0.04)),
        size=GRID):
    out = np.zeros((size, size), np.float32)
    tot = 0.0
    for res, w in layers:
        out += vnoise(res, rng, size) * w
        tot += w
    return out / tot


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def sample(H, x, z):
    fx = np.clip((x + SIZE / 2) / STEP, 0, GRID - 1.001)
    fz = np.clip((z + SIZE / 2) / STEP, 0, GRID - 1.001)
    ix, iz = int(fx), int(fz)
    tx, tz = fx - ix, fz - iz
    return float((H[iz, ix] * (1 - tx) + H[iz, ix + 1] * tx) * (1 - tz) +
                 (H[iz + 1, ix] * (1 - tx) + H[iz + 1, ix + 1] * tx) * tz)


def make_heightmap():
    rng = np.random.default_rng(SEED)
    ax = np.linspace(-SIZE / 2, SIZE / 2, GRID)
    X, Z = np.meshgrid(ax, ax)  # X varies along columns, Z along rows
    H = (fbm(rng) - 0.5) * 2 * 5.2 + (vnoise(140, rng) - 0.5) * 0.8
    # boss knoll: a gentle lift so the castle ruins sit on a hill
    H += 11.0 * np.exp(-((X - 172.0) ** 2 + (Z + 232.0) ** 2) / (2 * 75.0 ** 2))
    # mountain ring with ridged crests
    r = np.sqrt(X ** 2 + Z ** 2)
    m = smoothstep(370.0, 660.0, r)
    ridge = 1.0 - np.abs(2 * fbm(rng, ((5, 0.5), (10, 0.28), (20, 0.14),
                                        (40, 0.08))) - 1.0)
    ringvar = 0.65 + 0.7 * vnoise(3, rng)
    H += m * (16.0 + (ridge ** 2) * 150.0 * ringvar)
    # flatten POI pads to their local raw height
    for _name, px, pz, pr in POIS:
        target = sample(H, px, pz)
        d = np.sqrt((X - px) ** 2 + (Z - pz) ** 2)
        w = smoothstep(pr * 0.45, pr, d)
        H = target * (1 - w) + H * w
    # bench-cut paths (discs follow the post-pad terrain)
    H2 = H.copy()
    for x1, z1, x2, z2 in PATHS:
        dist = np.hypot(x2 - x1, z2 - z1)
        steps = max(2, int(dist // 6))
        for i in range(steps + 1):
            t = i / steps
            cx, cz = x1 + (x2 - x1) * t, z1 + (z2 - z1) * t
            target = sample(H2, cx, cz)
            d = np.sqrt((X - cx) ** 2 + (Z - cz) ** 2)
            w = smoothstep(7.0, 16.0, d)
            H = target * (1 - w) + H * w
    # castle complex: flat plateau + moat ring (axis-aligned rect, boss POI).
    # Rect half-extents match the curtain walls in scripts/world.gd; the
    # moat band sits just outside the wall line, drawbridge spans it south.
    CX0, CZ0, HX0, HZ0 = 172.0, -232.0, 52.0, 38.0
    tc = sample(H, CX0, CZ0)
    dxr = np.maximum(np.abs(X - CX0) - HX0, 0.0)
    dzr = np.maximum(np.abs(Z - CZ0) - HZ0, 0.0)
    dout = np.hypot(dxr, dzr)
    moat = -3.4 * (smoothstep(2.5, 7.5, dout) - smoothstep(10.5, 15.5, dout))
    base_c = tc + moat
    w_out = smoothstep(15.5, 40.0, dout)
    H = base_c * (1.0 - w_out) + H * w_out
    print(f"castle plateau h={tc:.2f} moat floor {tc - 3.4:.2f}")
    return H


# ---------------------------------------------------------------- textures
def pnoise(size, rng, beta):
    """Tileable periodic noise via filtered FFT phase noise."""
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    f2 = fx ** 2 + fy ** 2
    amp = 1.0 / np.power(f2 + 1e-4, beta / 2.0)
    phase = rng.random((size, size)) * 2 * np.pi
    spec = amp * np.exp(1j * phase)
    spec[0, 0] = 0
    img = np.real(np.fft.ifft2(spec))
    img -= img.min()
    img /= (img.max() + 1e-9)
    return img.astype(np.float32)


def wrap_normal(height, strength=2.0):
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    n = np.dstack([-gx, -gy, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-9
    return (n * 0.5 + 0.5)


def save_set(name, albedo, height, strength=2.0):
    alb = Image.fromarray((np.clip(albedo, 0, 1) * 255).astype(np.uint8))
    alb.save(os.path.join(OUT, f"terrain_{name}_albedo.jpg"), quality=90)
    nrm = Image.fromarray((wrap_normal(height, strength) * 255).astype(np.uint8))
    nrm.save(os.path.join(OUT, f"terrain_{name}_normal.png"))


def lerp3(a, b, t):
    a = np.array(a, np.float32)[None, None, :]
    b = np.array(b, np.float32)[None, None, :]
    return a * (1 - t[..., None]) + b * t[..., None]


def make_textures():
    rng = np.random.default_rng(SEED + 7)
    S = 512
    # grassland ground
    n1, n2 = pnoise(S, rng, 1.6), pnoise(S, rng, 2.8)
    alb = lerp3((0.30, 0.25, 0.15), (0.20, 0.32, 0.12), smoothstep(0.32, 0.68, n1))
    alb *= (0.78 + 0.45 * n2)[..., None]
    save_set("grass", alb, n1 * 0.6 + n2 * 0.4, 1.6)
    # dirt / worn earth
    n1, n2 = pnoise(S, rng, 1.8), pnoise(S, rng, 3.0)
    alb = lerp3((0.36, 0.28, 0.19), (0.24, 0.18, 0.12), smoothstep(0.3, 0.7, n1))
    alb *= (0.8 + 0.4 * n2)[..., None]
    save_set("dirt", alb, n1 * 0.5 + n2 * 0.5, 1.8)
    # rock with strata banding
    n1, n2 = pnoise(S, rng, 1.5), pnoise(S, rng, 2.6)
    yy = np.linspace(0, 1, S, dtype=np.float32)[:, None] * np.ones((1, S), np.float32)
    strata = 0.5 + 0.5 * np.sin(yy * 40.0 + n1 * 9.0)
    alb = lerp3((0.30, 0.29, 0.28), (0.52, 0.50, 0.47), strata)
    alb *= (0.78 + 0.45 * n2)[..., None]
    save_set("rock", alb, strata * 0.5 + n2 * 0.5, 2.4)
    # snow
    n1, n2 = pnoise(S, rng, 1.7), pnoise(S, rng, 3.2)
    alb = lerp3((0.80, 0.85, 0.94), (0.98, 0.99, 1.0), smoothstep(0.3, 0.75, n1))
    alb *= (0.92 + 0.12 * n2)[..., None]
    save_set("snow", alb, n2, 0.8)
    # RGBA shader-noise (patch masks / variation)
    chans = [pnoise(256, rng, b) for b in (1.4, 2.2, 3.0)]
    img = np.dstack(chans + [np.ones((256, 256), np.float32)])
    Image.fromarray((img * 255).astype(np.uint8)).save(
        os.path.join(OUT, "noise.png"))


def make_grass_blades():
    rng = np.random.default_rng(SEED + 13)
    S = 256
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    for _ in range(52):
        bx = rng.uniform(8, S - 8)
        hgt = rng.uniform(150, 248)
        lean = rng.uniform(-38, 38)
        w0 = rng.uniform(4.5, 8.5)
        hue = rng.uniform(-0.03, 0.05)
        segs = 9
        pts_l, pts_r = [], []
        for i in range(segs + 1):
            t = i / segs
            cx = bx + lean * t * t
            cy = S - hgt * t
            wdt = w0 * (1 - t) * 0.5 + 0.4
            pts_l.append((cx - wdt, cy))
            pts_r.append((cx + wdt, cy))
        base = (int(38 + hue * 200), int(72 + hue * 160), 26)
        tip = (int(118 + hue * 200), int(168 + hue * 120), 52)
        for i in range(segs):
            t = i / segs
            col = tuple(int(base[c] * (1 - t) + tip[c] * t) for c in range(3)) + (255,)
            quad = [pts_l[i], pts_r[i], pts_r[i + 1], pts_l[i + 1]]
            dr.polygon(quad, fill=col)
    im.save(os.path.join(OUT, "grass_blade.png"))


def _seg_dist_grid(X, Z, x1, z1, x2, z2):
    dx, dz = x2 - x1, z2 - z1
    L2 = dx * dx + dz * dz
    t = np.clip(((X - x1) * dx + (Z - z1) * dz) / max(L2, 1e-6), 0.0, 1.0)
    px, pz = x1 + t * dx, z1 + t * dz
    return np.hypot(X - px, Z - pz)


def make_terrain3d_assets(H):
    """Bake 1024x1024 height (float32 metres, row-major, row 0 = z=-SIZE/2)
    + RGBA control map (splat weights: grass, dirt, rock, snow) for the
    Terrain3D runtime import in world.gd. Layer rules mirror the former
    terrain.gdshader; POI paths bake in as worn dirt trails."""
    S3 = 1024
    sp = SIZE / (S3 - 1)
    Himg = Image.fromarray(H.astype(np.float32), mode="F").resize(
        (S3, S3), Image.BICUBIC)
    H3 = np.asarray(Himg).astype(np.float32)
    ax = np.linspace(-SIZE / 2, SIZE / 2, S3)
    X, Z = np.meshgrid(ax, ax)
    gy, gx = np.gradient(H3, sp)
    slope = 1.0 - 1.0 / np.sqrt(1.0 + gx * gx + gy * gy)
    rng = np.random.default_rng(SEED + 99)
    n1 = pnoise(S3, rng, 1.4)
    n2 = pnoise(S3, rng, 2.2)
    n3 = pnoise(S3, rng, 3.0)
    dm = smoothstep(0.52, 0.78, n1) * 0.85
    pdist = np.full((S3, S3), 1e9, np.float32)
    for (x1, z1, x2, z2) in PATHS:
        pdist = np.minimum(pdist, _seg_dist_grid(X, Z, x1, z1, x2, z2))
    path_w = 1.0 - smoothstep(1.1, 2.6, pdist)
    dm = np.maximum(dm, path_w * 0.92)
    # castle: worn-dirt courtyard inside the walls, muddy moat banks
    cdx = np.maximum(np.abs(X - 172.0) - 51.0, 0.0)
    cdz = np.maximum(np.abs(Z + 232.0) - 37.0, 0.0)
    cdout = np.hypot(cdx, cdz)
    inside_c = ((np.abs(X - 172.0) <= 51.0)
                & (np.abs(Z + 232.0) <= 37.0)).astype(np.float32)
    dm = np.maximum(dm, inside_c * 0.85)
    moat_band = smoothstep(1.0, 4.0, cdout) * (1.0 - smoothstep(13.0, 17.0, cdout))
    dm = np.maximum(dm, moat_band * 0.6)
    rm = smoothstep(0.16, 0.36, slope + (n2 - 0.5) * 0.07)
    sm = (smoothstep(58.0, 88.0, H3 + (n3 - 0.5) * 26.0)
          * (1.0 - smoothstep(0.30, 0.55, slope)))
    wg = 1.0 - dm
    wd = dm
    wg = wg * (1 - rm)
    wd = wd * (1 - rm)
    wr = rm
    wg = wg * (1 - sm)
    wd = wd * (1 - sm)
    wr = wr * (1 - sm)
    ws = sm
    wall = np.dstack([wg, wd, wr, ws])
    order = np.argsort(-wall, axis=2)
    wsrt = np.take_along_axis(wall, order, axis=2)
    base = order[:, :, 0].astype(np.uint32)
    over = order[:, :, 1].astype(np.uint32)
    denom = np.maximum(wsrt[:, :, 0] + wsrt[:, :, 1], 1e-6)
    blend = np.clip(wsrt[:, :, 1] / denom * 255.0 + 0.5, 0, 255).astype(np.uint32)
    # Terrain3D control pixel bitfield (doc/docs/controlmap_format.md):
    # base id <<27 | overlay id <<22 | blend <<14, manual mode (auto bit 0),
    # uv angle/scale index 0 (neutral), no hole/nav flags. Stored as raw
    # uint32 words in an RF image (Terrain3D reads the bits via usamplers).
    px = (base << 27) | (over << 22) | (blend << 14)
    H3.astype("<f4").tofile(os.path.join(OUT, "heightmap_1024.f32"))
    px.astype("<u4").tofile(os.path.join(OUT, "control_1024.f32"))
    print(f"terrain3d assets: h {float(H3.min()):.1f}..{float(H3.max()):.1f} m, "
          f"path px={int((path_w > 0.5).sum())}, snow px={int((ws > 0.5).sum())}")


def main():
    os.makedirs(OUT, exist_ok=True)
    H = make_heightmap()
    H.astype("<f4").tofile(os.path.join(OUT, "heightmap.bin"))
    make_terrain3d_assets(H)
    lo, hi = float(H.min()), float(H.max())
    prev = ((H - lo) / (hi - lo) * 255).astype(np.uint8)
    Image.fromarray(prev).resize((768, 768), Image.NEAREST).save(
        os.path.join(OUT, "heightmap_preview.png"))
    layout = {
        "world_size": SIZE, "grid": GRID, "bounds_radius": 555.0,
        "spawn": [0.0, 10.0],
        "pois": [{"name": n, "x": x, "z": z, "radius": r} for n, x, z, r in POIS],
        "paths": [list(p) for p in PATHS],
    }
    with open(os.path.join(OUT, "layout.json"), "w") as f:
        json.dump(layout, f, indent=1)
    make_textures()
    make_grass_blades()
    print(f"world data done: heights {lo:.1f}..{hi:.1f} m, "
          f"village h={sample(H, 0, 0):.2f} boss h={sample(H, 172, -232):.2f}")


if __name__ == "__main__":
    main()
