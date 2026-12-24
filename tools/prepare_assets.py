#!/usr/bin/env python3
"""Prepare shippable assets for EMBERFALL from the CC0 Quaternius packs.

Sources (CC0 1.0, public domain - see assets/models/CC0_LICENSE.txt):
  - Universal Base Characters [Standard]   (Superhero_Male/Female + hairstyles)
  - Universal Animation Library 1 [Standard] (43 clips, Godot/Unreal GLB)
  - Universal Animation Library 2 [Standard] (43 clips, Godot/Unreal GLB)

The character GLBs and both animation GLBs share the exact same 65-joint
skeleton (pelvis/spine_01/.../hand_r/thumb_01_r/...), so the game merges the
animation libraries at runtime with no retargeting.

This script:
  1. copies the character + hair glTFs, downscaling textures (4K -> 2K max,
     basecolour/roughness to JPEG) and rewriting the .gltf image URIs;
  2. copies the two UAL .glb animation libraries untouched;
  3. generates castle environment textures (flagstones, ashlar wall, wood,
     banner) with matching normal maps;
  4. synthesises all combat/UI audio (no external samples);
  5. draws the game icon.

Usage:
    python3 tools/prepare_assets.py --src /path/to/extracted/quaternius-packs
"""
import argparse
import json
import math
import os
import random
import shutil
import struct
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rel(*parts):
    return os.path.join(REPO, *parts)


# ---------------------------------------------------------------- textures
def process_texture(src, dst, max_size, to_jpeg=False, quality=90):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    im = Image.open(src).convert("RGB")
    if max(im.size) > max_size:
        im.thumbnail((max_size, max_size), Image.LANCZOS)
    if to_jpeg:
        im.save(dst, "JPEG", quality=quality, optimize=True)
    else:
        im.save(dst, "PNG", optimize=True)
    return os.path.basename(dst)


def build_character(src_dir, gltf_name, out_dir, tex_plan):
    """tex_plan: original filename -> (max_size, to_jpeg). Returns new names."""
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(src_dir, gltf_name), encoding="utf-8") as f:
        gltf = json.load(f)
    name_map = {}
    for img in gltf.get("images", []):
        uri = img.get("uri")
        if not uri or uri.startswith("data:"):
            continue
        max_size, to_jpeg = tex_plan.get(uri, (1024, False))
        ext = ".jpg" if to_jpeg else ".png"
        dst_name = os.path.splitext(os.path.basename(uri))[0] + ext
        cand = os.path.join(src_dir, uri)
        if not os.path.exists(cand):
            for alt in (uri.replace("_png.png", ".png"),
                        os.path.splitext(uri)[0] + ".png",
                        os.path.splitext(uri)[0] + ".jpg"):
                if os.path.exists(os.path.join(src_dir, alt)):
                    cand = os.path.join(src_dir, alt)
                    break
        process_texture(cand, os.path.join(out_dir, dst_name),
                        max_size, to_jpeg)
        if os.path.basename(uri) in (
                "T_Superhero_Male_Dark.png", "T_Superhero_Female_Dark.png",
                "T_Superhero_Female_Dark_BaseColor.png",
                "T_Superhero_Male_Dark_BaseColor.png"):
            p = os.path.join(out_dir, dst_name)
            recolor_skin_to_armor(Image.open(p)).save(
                p, "JPEG" if to_jpeg else "PNG",
                **({"quality": 90} if to_jpeg else {}))
        img["uri"] = dst_name
        name_map[uri] = dst_name
    base = os.path.splitext(gltf_name)[0].lower()
    out_gltf = base + ".gltf"
    out_bin = base + ".bin"
    with open(os.path.join(src_dir, gltf_name + ""), "rb") as f:
        pass
    bin_uri = gltf["buffers"][0]["uri"]
    shutil.copyfile(os.path.join(src_dir, bin_uri), os.path.join(out_dir, out_bin))
    gltf["buffers"][0]["uri"] = out_bin
    with open(os.path.join(out_dir, out_gltf), "w", encoding="utf-8") as f:
        json.dump(gltf, f)
    return out_gltf


def recolor_skin_to_armor(im):
    """Recolour bare-skin texels of the base-character atlas into dark
    steel-gambeson tones, keeping only the face (top-left of the atlas,
    same layout for male and female). Hands become gloves, feet boots.
    Luminance shading is preserved so muscle/padding detail still reads."""
    arr = np.asarray(im.convert("RGB")).astype(np.float32) / 255.0
    h, w = arr.shape[:2]
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    mx = arr.max(axis=2)
    mn = arr.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    skin = (r > 0.42) & (r - b > 0.07) & (sat > 0.16) & (sat < 0.85) & (mx > 0.3)
    # face keep-mask: ellipse over the face region (top-left), feathered
    yy, xx = np.mgrid[0:h, 0:w]
    dx = (xx / w - 0.155) / 0.20
    dy = (yy / h - 0.185) / 0.22
    d = np.sqrt(dx * dx + dy * dy)
    keep = np.clip((1.08 - d) / 0.22, 0.0, 1.0)
    keep_img = Image.fromarray((keep * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(4))
    keep = np.asarray(keep_img).astype(np.float32) / 255.0
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    base = np.array([0.36, 0.36, 0.42], np.float32)  # dark blue-steel gambeson
    shade = (0.50 + 0.90 * lum)[..., None]
    armored = base[None, None, :] * shade
    armored *= (0.92 + 0.16 * r)[..., None]
    blend = (skin.astype(np.float32) * (1.0 - keep))[..., None]
    out = arr * (1.0 - blend) + np.clip(armored, 0, 1) * blend
    return Image.fromarray((out * 255).astype(np.uint8))


def normal_from_height(height, strength=2.0):
    h = height.astype(np.float32)
    dx = np.gradient(h, axis=1) * strength
    dy = np.gradient(h, axis=0) * strength
    n = np.dstack([-dx, dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    rgb = ((n * 0.5 + 0.5) * 255).astype(np.uint8)
    return Image.fromarray(rgb, "RGB")


def add_noise(im, amount=18, seed=7):
    rng = np.random.default_rng(seed)
    arr = np.asarray(im).astype(np.int16)
    noise = rng.integers(-amount, amount + 1, arr.shape[:2])[..., None]
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8))


def flagstone_textures(size=1024, cells=6, seed=11):
    rng = random.Random(seed)
    cell = size // cells
    height = np.zeros((size, size), np.float32)
    albedo = np.zeros((size, size, 3), np.float32)
    for cy in range(cells):
        for cx in range(cells):
            x0, y0 = cx * cell, cy * cell
            jitter_h = rng.uniform(-0.25, 0.25)
            base = np.array([118, 106, 92], np.float32) * rng.uniform(0.82, 1.12)
            # rounded-rect mask so mortar joints read between stones
            mask = np.zeros((cell, cell), np.float32)
            inset = rng.randint(4, 10)
            mask[inset:-inset, inset:-inset] = 1.0
            mask = np.asarray(Image.fromarray((mask * 255).astype(np.uint8))
                              .filter(ImageFilter.GaussianBlur(3)), np.float32) / 255.0
            hh = (0.35 + jitter_h +
                  np.random.default_rng(rng.randint(0, 10**6))
                  .normal(0, 0.05, (cell, cell))) * mask
            height[y0:y0 + cell, x0:x0 + cell] = np.maximum(
                height[y0:y0 + cell, x0:x0 + cell], hh)
            tint = (base[None, None, :] * mask[..., None] +
                    np.array([52, 48, 44], np.float32) * (1 - mask[..., None]))
            albedo[y0:y0 + cell, x0:x0 + cell] = tint
    alb = add_noise(Image.fromarray(np.clip(albedo, 0, 255).astype(np.uint8)), 22, seed)
    alb = alb.filter(ImageFilter.GaussianBlur(0.6))
    return alb, normal_from_height(height, 3.0)


def ashlar_textures(size=1024, rows=8, seed=23):
    rng = random.Random(seed)
    height = np.zeros((size, size), np.float32)
    albedo = np.zeros((size, size, 3), np.float32)
    row_h = size // rows
    for r in range(rows):
        offset = (row_h // 2) if r % 2 else 0
        x = -offset
        while x < size:
            w = rng.randint(size // 4, size // 3)
            y0, y1 = r * row_h, (r + 1) * row_h
            x0, x1 = max(x, 0), min(x + w, size)
            if x1 > x0:
                inset = 5
                mask = np.zeros((y1 - y0, x1 - x0), np.float32)
                mask[inset:-inset, inset:-inset] = 1.0
                mask = np.asarray(Image.fromarray((mask * 255).astype(np.uint8))
                                  .filter(ImageFilter.GaussianBlur(2)), np.float32) / 255.0
                hh = (0.8 + rng.uniform(-0.15, 0.15)) * mask
                height[y0:y1, x0:x1] = np.maximum(height[y0:y1, x0:x1], hh)
                base = np.array([112, 102, 90], np.float32) * rng.uniform(0.8, 1.1)
                albedo[y0:y1, x0:x1] = (base[None, None, :] * mask[..., None] +
                                        np.array([46, 42, 38], np.float32) * (1 - mask[..., None]))
            x += w
    alb = add_noise(Image.fromarray(np.clip(albedo, 0, 255).astype(np.uint8)), 20, seed)
    return alb.filter(ImageFilter.GaussianBlur(0.6)), normal_from_height(height, 3.0)


def wood_texture(size=512, seed=5):
    rng = np.random.default_rng(seed)
    arr = np.zeros((size, size, 3), np.float32)
    plank_w = size // 4
    for p in range(4):
        base = np.array([104, 74, 44], np.float32) * rng.uniform(0.85, 1.15)
        x0 = p * plank_w
        grain = np.sin(np.linspace(0, 40, size)[:, None] * 0.8 +
                       rng.uniform(0, 6)) * 10
        block = base[None, None, :] + grain[..., None] * 0.6
        arr[:, x0:x0 + plank_w] = block
        arr[:, max(x0, x0):x0 + 3] = np.array([40, 28, 16], np.float32)  # plank gap
    im = add_noise(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), 14, seed)
    return im


def banner_texture(w=512, h=1024, seed=3):
    im = Image.new("RGB", (w, h), (122, 24, 30))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, w - 11, h - 11], outline=(201, 162, 62), width=6)
    cx, cy = w // 2, h // 2 - 60
    d.ellipse([cx - 130, cy - 130, cx + 130, cy + 130], outline=(201, 162, 62), width=10)
    # sword emblem: blade, guard, grip
    d.polygon([(cx - 9, cy - 150), (cx + 9, cy - 150), (cx + 9, cy + 70),
               (cx - 9, cy + 70)], fill=(224, 200, 120))
    d.polygon([(cx - 9, cy - 150), (cx + 9, cy - 150), (cx, cy - 185)],
              fill=(224, 200, 120))
    d.rectangle([cx - 55, cy + 70, cx + 55, cy + 88], fill=(224, 200, 120))
    d.rectangle([cx - 11, cy + 88, cx + 11, cy + 150], fill=(60, 40, 24))
    d.ellipse([cx - 18, cy + 150, cx + 18, cy + 186], fill=(201, 162, 62))
    # cloth grime
    rng = np.random.default_rng(seed)
    arr = np.asarray(im).astype(np.int16)
    arr += rng.integers(-16, 17, arr.shape[:2])[..., None]
    shade = np.linspace(0.82, 1.0, h)[:, None, None]
    arr = (arr * shade).astype(np.uint8)
    return Image.fromarray(arr)


# ------------------------------------------------------------------- audio
SR = 22050


def save_wav(name, samples):
    samples = np.clip(samples, -0.98, 0.98)
    data = (samples * 32767).astype("<i2")
    path = rel("assets", "audio", name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(data.tobytes())


def env_decay(n, attack=0.01, decay_tau=0.12):
    t = np.arange(n) / SR
    e = (1 - np.exp(-t / max(attack, 1e-4))) * np.exp(-t / decay_tau)
    return e


def tone(freq_start, freq_end, dur, kind="sine", seed=1):
    n = int(dur * SR)
    t = np.arange(n) / SR
    phase = 2 * np.pi * (freq_start * t +
                         (freq_end - freq_start) * t * t / (2 * dur))
    if kind == "sine":
        return np.sin(phase)
    if kind == "saw":
        return 2 * (phase / (2 * np.pi) % 1) - 1
    return np.sin(phase)


def noise_sweep_burst(dur, seed, f_lo, f_hi, tau):
    n = int(dur * SR)
    rng = np.random.default_rng(seed)
    white = rng.standard_normal(n)
    # crude sweeping band emphasis via AM + differentiation blend
    t = np.arange(n) / SR
    centre = f_lo + (f_hi - f_lo) * (t / dur)
    am = 0.6 + 0.4 * np.sin(2 * np.pi * centre * t)
    return white * am * env_decay(n, 0.03, tau)


def synth_audio():
    # sword swing whoosh
    save_wav("swing.wav", noise_sweep_burst(0.38, 11, 300, 1900, 0.13) * 0.7)
    # metal clash: inharmonic partials + click
    n = int(0.45 * SR)
    sig = np.zeros(n)
    for f, tau, a in [(2093, 0.16, 0.5), (2637, 0.12, 0.4), (3520, 0.09, 0.32),
                      (4698, 0.07, 0.22), (6220, 0.05, 0.14)]:
        sig += a * np.sin(2 * np.pi * f * np.arange(n) / SR) * env_decay(n, 0.002, tau)
    rng = np.random.default_rng(4)
    click = np.diff(np.concatenate([[0], rng.standard_normal(n)])) * env_decay(n, 0.001, 0.02)
    save_wav("clash.wav", (sig + click * 0.5) * 0.8)
    # block: brighter, shorter
    sig = np.zeros(n)
    for f, tau, a in [(2840, 0.09, 0.5), (4150, 0.07, 0.35), (5630, 0.05, 0.22)]:
        sig += a * np.sin(2 * np.pi * f * np.arange(n) / SR) * env_decay(n, 0.002, tau)
    save_wav("block.wav", (sig + click * 0.3) * 0.75)
    # flesh hits
    def fit(a, n):
        return np.pad(a, (0, max(0, n - len(a))))[:n]

    n18 = int(0.18 * SR)
    save_wav("flesh_hit.wav",
             (tone(165, 52, 0.18) * env_decay(n18, 0.004, 0.06) +
              fit(noise_sweep_burst(0.12, 9, 900, 300, 0.04), n18) * 0.5) * 0.9)
    n32 = int(0.32 * SR)
    save_wav("heavy_hit.wav",
             (tone(120, 38, 0.32) * env_decay(n32, 0.004, 0.11) +
              fit(noise_sweep_burst(0.2, 10, 700, 180, 0.06), n32) * 0.6) * 0.95)
    # roll
    save_wav("roll.wav", noise_sweep_burst(0.35, 21, 1400, 350, 0.11) * 0.4)
    # spell cast: rising saw shimmer
    n = int(0.5 * SR)
    cast = tone(180, 1250, 0.5, "saw") * 0.35 + tone(360, 2500, 0.5) * 0.2
    cast *= env_decay(n, 0.06, 0.22)
    save_wav("spell_cast.wav", cast)
    # spell impact: boom + burst
    m = int(0.55 * SR)
    boom = (tone(300, 60, 0.55) * env_decay(m, 0.003, 0.16) * 0.8 +
            fit(noise_sweep_burst(0.4, 31, 2500, 200, 0.12), m) * 0.55)
    save_wav("spell_hit.wav", boom)
    # death groan
    d = int(0.7 * SR)
    save_wav("death.wav",
             (tone(210, 48, 0.7, "saw") * 0.3 + tone(105, 30, 0.7) * 0.4) *
             env_decay(d, 0.03, 0.3))
    # UI click
    save_wav("ui_click.wav", tone(1250, 900, 0.07) * env_decay(int(0.07 * SR), 0.002, 0.03) * 0.5)
    # victory arpeggio
    sig = np.zeros(int(1.4 * SR))
    for i, f in enumerate([330, 415, 494, 659]):
        start = int(i * 0.14 * SR)
        seg = tone(f, f, 0.7) * env_decay(int(0.7 * SR), 0.005, 0.25) * 0.4
        sig[start:start + len(seg)] += seg
    save_wav("victory.wav", sig)
    # looping wind: smoothed noise, crossfaded ends
    n = int(6 * SR)
    rng = np.random.default_rng(77)
    pink = np.cumsum(rng.standard_normal(n))
    pink -= np.linspace(pink[0], pink[-1], n)
    pink = np.convolve(pink, np.ones(400) / 400, mode="same")
    pink /= np.max(np.abs(pink))
    fade = int(0.8 * SR)
    w = np.linspace(0, 1, fade)
    pink[-fade:] = pink[-fade:] * (1 - w) + pink[:fade] * w
    save_wav("wind_loop.wav", pink * 0.32)


def make_icon():
    im = Image.new("RGB", (256, 256), (18, 20, 28))
    d = ImageDraw.Draw(im)
    d.ellipse([38, 38, 218, 218], outline=(90, 70, 60), width=4)
    cx, cy = 128, 128
    # diagonal sword
    d.line([(cy - 62, cx + 78), (cy + 66, cx - 82)], fill=(210, 214, 220), width=14)
    d.polygon([(cy + 52, cx - 110), (cy + 82, cx - 66), (cy + 66, cx - 82)],
              fill=(210, 214, 220))
    d.line([(cy - 74, cx + 66), (cy + 58, cx + 98)], fill=(201, 162, 62), width=10)
    d.ellipse([cy - 92, cx + 62, cy - 64, cx + 90], fill=(150, 40, 36))
    # ember dots
    rng = random.Random(4)
    for _ in range(26):
        x, y = rng.uniform(20, 236), rng.uniform(20, 236)
        r = rng.uniform(1.5, 4)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(232, 126, 44))
    im.save(rel("icon.png"))


# -------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True,
                    help="folder containing the extracted Quaternius packs")
    args = ap.parse_args()
    src = args.src

    def find(*suffixes):
        hits = []
        for root, _dirs, files in os.walk(src):
            for f in files:
                if any(f.endswith(s) for s in suffixes):
                    hits.append(os.path.join(root, f))
        return hits

    def locate(filename):
        for p in find(filename):
            if os.path.basename(p) == filename:
                return p
        raise FileNotFoundError(filename)

    char_root = os.path.dirname(os.path.dirname(
        locate("Superhero_Male_FullBody.gltf")))
    # locate() returns .../Godot - UE/<file>; its parent is 'Base Characters'.
    base_chars_dir = os.path.dirname(locate("Superhero_Male_FullBody.gltf"))
    hair_dir = os.path.join(os.path.dirname(char_root), "Hairstyles",
                            "Origin at 0", "glTF (Godot)")
    if not os.path.isdir(hair_dir):
        hair_dir = os.path.dirname(locate("Hair_Long.gltf"))

    body_plan = {
        "T_Superhero_Male_Dark.png": (2048, True),
        "T_Superhero_Female_Dark.png": (2048, True),
        "T_Superhero_Female_Dark_BaseColor.png": (2048, True),
        "T_Superhero_Male_Dark_BaseColor.png": (2048, True),
        "T_Superhero_Male_Normal.png": (2048, False),
        "T_Superhero_Female_Normal.png": (2048, False),
        "T_Superhero_Male_Roughness.png": (1024, False),
        "T_Superhero_Female_Roughness.png": (1024, False),
        "T_Eye_Brown.png": (512, False),
        "T_Eye_Normal.png": (512, False),
        "T_Eye_Normal_png.png": (512, False),
    }
    hair_plan = {
        "T_Hair_1_BaseColor.png": (1024, True),
        "T_Hair_1_Normal.png": (1024, False),
        "T_Hair_1_Normal_png.png": (1024, False),
        "T_Hair_2_BaseColor.png": (1024, True),
        "T_Hair_2_Normal.png": (1024, False),
        "T_Hair_2_Normal_png.png": (1024, False),
    }

    print("hero_male ...")
    build_character(base_chars_dir, "Superhero_Male_FullBody.gltf",
                    rel("assets", "models", "hero_male"),
                    {**body_plan, **hair_plan})
    print("hero_female ...")
    build_character(base_chars_dir, "Superhero_Female_FullBody.gltf",
                    rel("assets", "models", "hero_female"),
                    {**body_plan, **hair_plan})
    print("hair_long ...")
    build_character(hair_dir, "Hair_Long.gltf",
                    rel("assets", "models", "hair_long"), hair_plan)
    print("hair_buzzed ...")
    build_character(hair_dir, "Hair_Buzzed.gltf",
                    rel("assets", "models", "hair_buzzed"), hair_plan)

    print("animation libraries ...")
    os.makedirs(rel("assets", "models"), exist_ok=True)
    shutil.copyfile(locate("UAL1_Standard.glb"), rel("assets", "models", "ual1.glb"))
    shutil.copyfile(locate("UAL2_Standard.glb"), rel("assets", "models", "ual2.glb"))

    lic_src = locate("License_Standard.txt") if find("License_Standard.txt") else None
    if lic_src:
        shutil.copyfile(lic_src, rel("assets", "models", "CC0_LICENSE.txt"))

    print("environment textures ...")
    env = rel("assets", "textures", "env")
    os.makedirs(env, exist_ok=True)
    alb, nrm = flagstone_textures()
    alb.save(os.path.join(env, "stone_floor.jpg"), quality=90)
    nrm.save(os.path.join(env, "stone_floor_normal.png"))
    alb, nrm = ashlar_textures()
    alb.save(os.path.join(env, "stone_wall.jpg"), quality=90)
    nrm.save(os.path.join(env, "stone_wall_normal.png"))
    wood_texture().save(os.path.join(env, "wood.jpg"), quality=90)
    banner_texture().save(os.path.join(env, "banner.png"))

    print("audio ...")
    synth_audio()
    print("icon ...")
    make_icon()
    print("done.")


if __name__ == "__main__":
    main()
