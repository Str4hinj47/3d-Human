"""Trims, levels and packs the CC0 recordings: python tools/castle/sounds.py <folder with OpenGameArt downloads> <app folder>   (needs numpy, soundfile)"""
import os
import re
import sys

import numpy as np
import soundfile

SOURCE, OUT = sys.argv[1:3]
os.makedirs(OUT, exist_ok=True)
files = sorted(os.path.join(d, f) for d, _, fs in os.walk(SOURCE) for f in fs)
# name in the app: (which recordings, loudness, longest)
WANT = {
    'clash': (r'sword-knife-clash', 0.20, 1.1), 'shield': (r'wood_hit_0', 0.22, 0.7), 'metal': (r'metal_hit_0', 0.18, 0.7), 'hit': (r'100-CC0-SFX_0/hit_0', 0.2, 0.7),
    'step': (r'boots-leather-step', 0.10, 0.45), 'chain': (r'chain_0', 0.07, 0.6), 'swing': (r'tube-plastic-whoosh|sound_effects/whoosh', 0.12, 0.7),
    'grunt': (r'3grunt', 0.13, 0.8), 'yell': (r'1yell', 0.14, 1.4), 'die': (r'enemy_dead', 0.15, 1.6), 'bell': (r'bell_0', 0.12, 3), 'thump': (r'thump', 0.2, 1),
    'wind': (r'wind woosh', 0.05, 16), 'fire': (r'torchBurning', 0.06, 14),
}
for name, (pattern, level, longest) in WANT.items():
    for n, f in enumerate([f for f in files if re.search(pattern, f)]):
        x, rate = soundfile.read(f, always_2d=True)
        x = x.mean(1)
        if rate > 44100:
            x, rate = x[::rate // 44100], rate // (rate // 44100)
        loop = name in ('wind', 'fire')
        if not loop:
            loud = np.nonzero(np.abs(x) > np.abs(x).max() * 0.03)[0]
            x = x[max(0, loud[0] - 100):loud[-1] + 1]
        x = x[:int(longest * rate)]
        fade = min(len(x) // 3, int(0.06 * rate))
        if loop:  # the end runs into the start
            k = min(rate, len(x) // 4)
            ramp = np.linspace(0, 1, k)
            x[:k] = x[:k] * ramp ** 0.5 + x[-k:] * (1 - ramp) ** 0.5
            x = x[:-k]
        else:
            x[-fade:] *= np.linspace(1, 0, fade)
        power = np.sort(np.convolve(x ** 2, np.ones(1024) / 1024, 'same'))[int(len(x) * 0.9)] ** 0.5
        x = np.tanh(x * level / max(power, 1e-6))
        soundfile.write(f'{OUT}/{name}{n}.mp3', x, rate, format='MP3', subtype='MPEG_LAYER_III', compression_level=0.6)
        print(name, n, os.path.basename(f), f'{len(x) / rate:.2f} s, peak {np.abs(x).max():.2f}')
