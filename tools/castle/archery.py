"""Cuts the long CC0 archery recordings into single sounds: python tools/castle/archery.py <folder with the .wav files> <app folder>   (needs numpy, soundfile)"""
import glob
import sys

import numpy as np
import soundfile

SOURCE, OUT = sys.argv[1:3]
# name in the app: (recordings, how many takes, loudness, longest, cut out of a long take)
WANT = {
    'draw': (['English_Longbow_Draw'], 4, 0.07, 1.5), 'nock': (['English_Longbow_Nock_Arrow'], 3, 0.09, 0.5), 'loose': (['English_Longbow_Shoot', 'Scythian_Recurve_Shoot'], 4, 0.22, 0.6),
    'pass': (['Scythian_Recurve_Arrow_Passby', 'Scythian_Recurve_Heavy_Arrow_Passby'], 3, 0.1, 0.7), 'quiver': (['arrow-grab-from-quiver'], 4, 0.09, 0.6),
}


def takes(x, rate, tail):
    """The loud stretches of a recording, each with a little air around it."""
    step = rate // 100
    level = np.array([np.sqrt((x[i:i + step] ** 2).mean()) for i in range(0, len(x) - step, step)])
    on = level > max(np.percentile(level, 30) * 2.5, level.max() * 0.05)
    out, start, quiet = [], None, 0
    for i, loud in enumerate(on):
        if loud:
            start, quiet = i if start is None else start, 0
        elif start is not None:
            quiet += 1
            if quiet > 18:
                out.append((start, i - quiet + tail))
                start = None
    if start is not None:
        out.append((start, len(on)))
    return [x[max(0, a * step - step // 2):b * step] for a, b in out if b - a > 5]


for name, (sources, count, level, longest) in WANT.items():
    found = []
    for s in sources:
        each = []
        for f in sorted(glob.glob(f'{SOURCE}/{s}*.wav')):
            x, rate = soundfile.read(f, always_2d=True)
            x = x.mean(1)
            if rate > 48000:
                k = rate // 48000
                x, rate = x[:len(x) // k * k].reshape(-1, k).mean(1), rate // k
            each += [(t, rate) for t in takes(x, rate, 32 if name == 'loose' else 4)]  # the string hums on
        print(s, [f'{len(t) / r:.2f}' for t, r in each])
        found.append(each)
    # in turn from each source, the longest takes first
    order = []
    for each in found:
        each.sort(key=lambda t: -min(len(t[0]) / t[1], longest))
    while len(order) < count and any(found):
        for each in found:
            if each:
                order.append(each.pop(0))
    for n, (x, rate) in enumerate(order[:count]):
        x = x[:int(longest * rate)].copy()
        fade = min(len(x) // 3, int(0.08 * rate))
        x[-fade:] *= np.linspace(1, 0, fade)
        power = np.sort(np.convolve(x ** 2, np.ones(1024) / 1024, 'same'))[int(len(x) * 0.9)] ** 0.5
        soundfile.write(f'{OUT}/{name}{n}.mp3', np.tanh(x * level / max(power, 1e-6)), rate, format='MP3', subtype='MPEG_LAYER_III', compression_level=0.6)
        print(' ', name, n, f'{len(x) / rate:.2f} s')
