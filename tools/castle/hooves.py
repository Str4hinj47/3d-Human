"""Packs the CC0 horse recordings into the game's sounds: python tools/castle/hooves.py <folder with the .wav files> <app folder>   (needs numpy, soundfile)

The recordings are single hoof strikes and calls cut from CC0 Freesound originals by the horse game at
https://github.com/mwtorq/ari_horse_game (unity/Assets/Sound/Resources/Sound), credited in the README.
Download them with, for each file (B = unity/Assets/Sound/Resources/Sound):
  gh api -H "Accept: application/vnd.github.raw" repos/mwtorq/ari_horse_game/contents/$B/Hoof/Grass/gallop_01.wav > Hoof_Grass_gallop_01.wav
"""
import os
import sys

import numpy as np
import soundfile

SOURCE, OUT = sys.argv[1:3]
os.makedirs(OUT, exist_ok=True)
files = sorted(os.path.join(SOURCE, f) for f in os.listdir(SOURCE) if f.endswith('.wav'))
# name in the app: (which recordings, loudness, longest)
WANT = {
    'hoof': (['Hoof_Grass_walk', 'Hoof_Dirt_walk'], 0.16, 0.5), 'hoofrun': (['Hoof_Dirt_canter', 'Hoof_Grass_gallop'], 0.18, 0.5),
    'hoofstone': (['Hoof_Stone_walk', 'Hoof_Stone_trot'], 0.16, 0.5), 'hoofstonerun': (['Hoof_Stone_gallop'], 0.18, 0.5),
    'hoofwood': (['Hoof_Wood_walk'], 0.16, 0.5), 'whinny': (['Horse_Voice_whinny'], 0.14, 3), 'snort': (['Horse_Voice_snort'], 0.14, 1.5),
}
for name, (patterns, level, longest) in WANT.items():
    for n, f in enumerate([f for f in files if any(p in os.path.basename(f) for p in patterns)]):
        x, rate = soundfile.read(f, always_2d=True)
        x = x.mean(1)
        if rate > 44100:
            x, rate = x[::rate // 44100], rate // (rate // 44100)
        loud = np.nonzero(np.abs(x) > np.abs(x).max() * 0.03)[0]
        x = x[max(0, loud[0] - 100):loud[-1] + 1]
        x = x[:int(longest * rate)]
        fade = min(len(x) // 3, int(0.06 * rate))
        x[-fade:] *= np.linspace(1, 0, fade)
        power = np.sort(np.convolve(x ** 2, np.ones(1024) / 1024, 'same'))[int(len(x) * 0.9)] ** 0.5
        x = np.tanh(x * level / max(power, 1e-6))
        soundfile.write(f'{OUT}/{name}{n}.mp3', x, rate, format='MP3', subtype='MPEG_LAYER_III', compression_level=0.6)
        print(name, n, os.path.basename(f), f'{len(x) / rate:.2f} s, peak {np.abs(x).max():.2f}')
