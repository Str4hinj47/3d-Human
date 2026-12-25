"""Builds the king's castle and his city in Blender (5.x).

    blender -b -P tools/king/build.py -- <textures from textures.py> <out folder> [pictures: 0 or 1]

Writes king.glb (shapes, with the shade in their corners as vertex colours; the app puts the pictures on) and king.json (what
is solid, what can be walked on, and where people and things belong). Axes are the app's: x east, y up, z south, metres, with
the middle of the castle at 0 and the ground at 0. The gate looks south, to the city.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa

ARGS = sys.argv[sys.argv.index('--') + 1:]
TEX, OUT = map(os.path.abspath, ARGS[:2])
SHOW = len(ARGS) > 2 and ARGS[2] != '0'
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- the castle: outer wall
S, OUTER, THICK = 85, 13.0, 4.0
G = 10.5  # the gate's towers stand this far off the middle
WALL = dict(high=OUTER, thick=THICK)
long = S - G - 5
along(-S, S, -G - 5, S, gaps=[(long - 4.7, long - 2.1)], **WALL)  # the front; the stairs come up beside the gate
along(G + 5, S, S, S, gaps=[(2.1, 4.7)], **WALL)
along(S, S, S, -S, door=(54.0, 56.0, 2.9), **WALL)  # east, with the postern at z = 30
along(S, -S, -S, -S, **WALL)
along(-S, -S, -S, S, **WALL)
for x, z, r, h, roof, f in ((-S, S, 8, 21, None, -0.8), (S, S, 8, 21, None, 0.8), (S, -S, 8, 22, 1.9, 2.4), (-S, -S, 8, 22, 1.9, -2.4), (-49, S + 1, 6.3, 18.5, None, 0), (49, S + 1, 6.3, 18.5, None, 0),
                            (S + 1, -5, 6.3, 18.5, None, pi / 2), (-S - 1, 0, 6.3, 18.5, None, -pi / 2), (S + 1, 55, 5, 17, None, pi / 2), (-S - 1, 45, 5, 17, None, -pi / 2), (-S - 1, -45, 5, 17, None, -pi / 2), (S + 1, -46, 5, 17, None, pi / 2),
                            (0, -S - 1, 7, 20, None, pi), (-43, -S - 1, 5, 17, None, pi), (43, -S - 1, 5, 17, None, pi)):
    tower(x, z, r, h, roof, flag=roof is None and r > 6, face=f)
    if roof is None:
        spot('tower', x, z, h, f)
spots['walk'] = [[*a, *b, OUTER] for a, b in (((-76, S), (-57, S)), ((-41, S), (-21, S)), ((22, S), (41, S)), ((57, S), (76, S)), ((S, 76), (S, 62)), ((S, 48), (S, 4)), ((-S, 76), (-S, 52)), ((-S, 38), (-S, 8)), ((S, -14), (S, -39)), ((-S, -8), (-S, -38)))]


def gatehouse(z, g, r, high, wide, tall, z0, z1):
    """Two towers with a vaulted way between them; `wide` and `tall`: the way through."""
    for s in (-1, 1):
        tower(s * g, z, r, high, face=s * 0.4, batter=0.25)
        a, b = sorted((s * wide / 2, s * g))
        box('stone', a, b, -8, high - 4, z0, z1, 0.97)
        solid(a, b, -8, high - 4, z0, z1)
    arch('stone', -wide / 2, wide / 2, high - 4, z0, z1, tall - wide / 2)
    solid(-g, g, tall, high - 4, z0, z1)
    quad('paving', (-g, high - 4, z1), (g, high - 4, z1), (g, high - 4, z0), (-g, high - 4, z0))
    e = g - r * 0.7
    box('stone', -g, g, high - 4, high - 3, z1 - 0.5, z1 + 0.35, 1.0, '')
    solid(-g, g, high - 4, high - 2.2, z1 - 0.5, z1 + 0.35)
    n = int(2 * e / 1.1)
    for i in range(n):
        x = (i + 0.5) * 2 * e / n - e
        box('block', x - 0.2, x + 0.2, high - 5, high - 4, z1, z1 + 0.4, 0.8, 'k', 9)
    merlons('stone', -e, e, high - 3, z1 - 0.5, z1 + 0.35, 1.2, 0.8)
    box('stone', -g, g, high - 4, high - 3, z0, z0 + 0.4, 1.0, '')
    box('paving', -wide / 2, wide / 2, -1, 0.05, z0 - 0.5, z1 + 0.5)
    floor(-wide / 2, wide / 2, z0 - 0.5, z1 + 0.5, 0.05)
    floor(-g, g, z0, z1, high - 4)


gatehouse(88, G, 7.0, 24, 6.0, 7.0, 79.5, 92.5)
for s in (-1, 1):
    spot('gatetower', s * G, 88, 24)
    spot('banner', s * G, 95.75, 18.5)
    spot('gateroof', s * 1.8, 90, 20)
    quad('dark', (s * 2.45 - 0.25, 8.2, 92.56), (s * 2.45 + 0.25, 8.2, 92.56), (s * 2.45 + 0.25, 9.4, 92.56), (s * 2.45 - 0.25, 9.4, 92.56), DARK)
box('block', -1.7, 1.7, 13.4, 17.4, 92.4, 92.8, 1.05, 'k')  # the king's arms hang here
spot('arms', 0, 92.9, 15.4)
# the sill, and the pier on the far bank of the moat
box('block', -4.2, 4.2, -8, 0.05, 92, 93.4, 0.9)
floor(-4, 4, 92, 93.4, 0.05)
box('block', -4.0, 4.0, -8, 0.05, 105.4, 114, 0.9)
floor(-4, 4, 105.4, 115, 0.05)
for s in (-1, 1):
    a, b = sorted((s * 3.2, s * 4.0))
    box('block', a, b, 0, 1.0, 105.4, 114, 1.0)
    solid(a, b, -2, 1.0, 105.4, 114)
    for z in (105.3, 113.1):
        box('block', a - 0.15, b + 0.15, 0, 1.7, z, z + 1.2, 1.05)
# stairs up to the walk on both sides of the gate
for s in (-1, 1):
    a, b = sorted((s * 17.6, s * 20.2))
    box('block', a, b, 0, OUTER, S - 4.6, S - 2, 0.95, 'b')
    solid(a, b, 0, OUTER, S - 4.6, S - 2)
    floor(a, b, S - 4.6, S - 2, OUTER)
    box('stone', a, b, OUTER, OUTER + 0.9, S - 4.75, S - 4.45, 1.0, '')
    solid(a, b, OUTER, OUTER + 0.9, S - 4.75, S - 4.5)
    steps(s * 38.2, s * 20.2, S - 4.4, S - 2, 0, OUTER, 40)
spot('winch', 24, S + 0.2, OUTER + 0.03, pi)
spot('stairs', 38.8, S - 3.2)

# ---------------------------------------------------------------- the inner ward
I, TOP = 42, 15.0
F, R = -4, -78  # its front and rear walls
WALL = dict(high=TOP, thick=3.5)
along(-I, F, -8.5, F, **WALL)
along(8.5, F, I, F, **WALL)
along(I, F, I, R, **WALL)
along(I, R, -I, R, **WALL)
along(-I, R, -I, F, **WALL)
for x, z in ((-I, F), (I, F), (I, R), (-I, R)):
    tower(x, z, 6, 22, 2.1, face=math.atan2(x, z - (F + R) / 2))
gatehouse(-2, 8.0, 5.2, 22, 5.0, 6.0, -8.0, 1.6)
for s in (-1, 1):
    spot('gatetower', s * 8.0, -2, 22)
    spot('banner', s * 8.0, 3.95, 15)
spots['walk'] += [[-34, F, -15, F, TOP], [15, F, 34, F, TOP]]

# ---- the keep
KH = 36
with at(0, -56):
    w, d = 17, 14
    box('stone', -w, w, -2, KH, -d, d, 1.0, 'bt')
    solid(-w, w, -2, KH + 4, -d, d)
    for y in (12, 23.5):
        box('block', -w - 0.2, w + 0.2, y, y + 0.4, -d - 0.2, d + 0.2, 0.95, '')
    for turn in around():
        half, deep = (w, d) if abs(turn) != pi / 2 else (d, w)
        quad('block', (-half, -2, deep + 1.6), (half, -2, deep + 1.6), (half, 4.5, deep + 0.02), (-half, 4.5, deep + 0.02), 0.9)
        for x in (-half / 3, half / 3):
            box('block', x - 0.9, x + 0.9, -2, KH - 3, deep, deep + 0.8, 0.97, 'bk')
            quad('block', (x - 0.9, KH - 3, deep + 0.8), (x + 0.9, KH - 3, deep + 0.8), (x + 0.9, KH - 1.8, deep), (x - 0.9, KH - 1.8, deep), 0.9)
        for i in (-1, 0, 1):
            for y, h in ((6.8, 2.4), (15.2, 4.2), (26.2, 3.6)):
                if turn or i or y > 7:
                    window(i * half * 0.6, y, 1.9, h, deep)
        n = int(half * 2 / 1.2)
        for i in range(n):
            x = (i + 0.5) * half * 2 / n - half
            box('block', x - 0.2, x + 0.2, KH - 1.1, KH, deep, deep + 0.65, 0.8, 'k', 9)
        box('stone', -half - 0.6, half + 0.6, KH - 0.1, KH + 1.1, deep + 0.05, deep + 0.65, 1.0, '')
        merlons('stone', -half + 3, half - 3, KH + 1.1, deep + 0.05, deep + 0.65, 1.7, 1.1, 1.1)
    quad('paving', (-w, KH, d), (w, KH, d), (w, KH, -d), (-w, KH, -d))
    with at(0, 0, pi / 2, KH):
        gable('slate', 2 * d - 6, 2 * w - 7, 0.4, 11.5, 0.3, 0.3, 1.0, 'stone')
    for x in (-w, w):
        for z in (-d, d):
            tower(x, z, 4.3, 43, 2.6, face=math.atan2(x, z), foot=-2, sides=22)
    with at(0, 0, 0, 1.6):  # the door, at the head of its steps, in a porch
        box('stone', -3.4, 3.4, -1.6, 7.6, d, d + 2, 1.0, 'bk')
        doorway(0, 3.4, 5.6, d + 2)
        with at(0, d + 0.4):
            gable('slate', 7.2, 3.0, 7.4, 10.6, 0.3, 0.2, 1.0, 'stone')
    solid(-3.4, 3.4, -1, 9, d, d + 2)
box('block', -5, 5, -1, 1.6, -42, -37, 0.95)
box('paving', -5, 5, 1.6, 1.64, -42, -37)
solid(-5, 5, -1, 1.5, -42, -37)
floor(-5, 5, -42, -37, 1.62)
with at(0, 0, -pi / 2):  # along x is now to the south
    steps(-32.4, -37, -5, 5, 0, 1.6, 7)
spot('king', 0, -38.2, 1.62)
spot('champion', 0, -22)
for s in (-1, 1):
    spot('banner', s * 9, -41.1, 21.5)
    spot('kingsguard', s * 6.8, -33)
    spot('kingsguard', s * 11, -26)

with at(31, -44):  # the great hall
    hall(13, 40, 10.5, 19, windows=6)
with at(-30, -46):  # the chapel
    hall(12, 28, 10, 18.5, windows=4, tall=4)
    with at(-8.2, 10):
        steeple(3.4, 25, 40, 18.5)

quad('paving', (-I + 1.7, 0.06, F - 1.7), (I - 1.7, 0.06, F - 1.7), (I - 1.7, 0.06, R + 1.7), (-I + 1.7, 0.06, R + 1.7), 0.95, 3.5)
quad('paving', (-4, 0.06, 79.5), (4, 0.06, 79.5), (4, 0.06, F + 5), (-4, 0.06, F + 5), 0.95, 3.5)

# ---------------------------------------------------------------- the outer ward
with at(-73, 0):  # barracks
    hall(11, 74, 6.2, 12.5, 'stone', 'tile', 9, 1.8)
spot('barracks', -64, 41)
with at(73.5, -22):  # stables, open to the yard
    box('stone', -6, 6, -0.5, 4.8, -26, 26, 1.0, 'btl')
    quad('planks', (5.95, 0, -26), (5.95, 0, 26), (5.95, 4.8, 26), (5.95, 4.8, -26), 0.7)
    gable('tile', 13, 52, 4.8, 9.5, 0.6, 0.22, (0.75, 0.6, 0.5), 'planks')
    for i in range(12):
        z = -26 + i * 52 / 11
        box('timber', -6.2, -5.9, 0, 4.8, z - 0.14, z + 0.14, 0.8)
        if 0 < i < 11:
            box('planks', -5.8, 5.9, 0, 1.5, z - 0.05, z + 0.05, 0.85)
    box('timber', -6.2, -5.9, 4.5, 4.8, -26, 26, 0.75)
    solid(-6.2, 6, -1, 6, -26, 26, 'wood')
    hay(-9, 18), hay(-9.5, -8, 1.0)
for x, z, t, w, d, n, seed, shop in ((-52, 58, 1, 9, 12, 2, 5, True), (52, 58, -1, 9, 13, 2, 9, False), (56, 34, -1, 7, 9, 2, 12, False), (-54, 36, 1, 8, 10, 1, 15, True)):
    with at(x, z, t * pi / 2):
        house(w, d, n, seed, shop)
well(20, 34)
cart(-20, 40, 0.6), cart(38, 12, -1.9)
for x, z in ((-28, 66), (-29, 65.2), (-27.4, 65), (12, 62), (12.8, 62.6), (45, 40), (46, 40.4)):
    barrel(x, z)
for x, z, s in ((-31, 67, 1.0), (-32.1, 67, 0.8), (14, 63.5, 0.9), (44, 42, 1.0), (-40, 20, 1.1), (-41.4, 20, 0.9)):
    crate(x, z, s, rnd.random())
crate(-40.2, 20, 0.7, 0.4, 1.1)
hay(-30, 14), hay(-33, 12.5, 1.0)
for x, z in ((-22, 22), (-26, 25), (-19, 27)):  # posts to practise on
    with at(x, z, rnd.random() * 6):
        box('timber', -0.09, 0.09, 0, 1.9, -0.09, 0.09, 0.8)
        beam('timber', (-0.6, 1.4, 0), (0.6, 1.4, 0), 0.1, 0.1, 0.8)
        drum('cloth', 0, 0, [(0.2, 0.8), (0.26, 1.2), (0.2, 1.55)], 10, (0.8, 0.65, 0.4))
        pillar(0, 0, 0.3, 0, 1.8, 'wood')
for x, z in ((-12, 10), (12, 10), (-12, 70), (12, 70), (-22, -14), (22, -14), (-8, -33), (8, -33)):  # fire baskets
    drum('iron', x, z, [(0.05, 0), (0.05, 1.2), (0.3, 1.5), (0.34, 1.85)], 10, 0.5)
    pillar(x, z, 0.3, 0, 1.8)
    spot('fire', x, z, 1.75)
spots['beat'] = [[-10, 66, -10, 14], [8, 14, 8, 66], [-43, 8, -43, 70], [42, 66, 42, 18], [-34, 8, 34, 8], [30, 74, -30, 74], [62, 10, 62, -40]]
spots['beat2'] = [[-10, -14, -10, -28], [10, -28, 10, -14], [-18, -20, 18, -20]]

with at(S + 2, 30):  # the footbridge to the postern
    for i in range(48):
        x = 0.6 + i * 0.52
        box('planks', x, x + 0.48, -0.04 + 0.02 * rnd.random(), 0.06 + 0.02 * rnd.random(), -0.95, 0.95, 0.8 + 0.3 * rnd.random(), '', 4)
    for s in (-1, 1):
        beam('timber', (0.6, -0.15, s * 0.8), (25.4, -0.15, s * 0.8), 0.2, 0.22, 0.7)
        beam('timber', (1.2, 0.95, s), (25, 0.95, s), 0.09, 0.09, 0.75)
        for i in range(9):
            box('timber', 1.2 + i * 2.95, 1.3 + i * 2.95, -0.2, 0.95, s - 0.05, s + 0.05, 0.75)
        for x in (6, 12, 18):
            box('timber', x - 0.12, x + 0.12, -8, -0.2, s * 0.8 - 0.12, s * 0.8 + 0.12, 0.7)
    floor(-0.5, 26, -1.0, 1.0, 0.06)
spot('postern', S + 4.5, 30, 0, -pi / 2)
spot('landing', S + 29, 30, 0, -pi / 2)

# ---------------------------------------------------------------- the city
use('city')
CX, CZ0, CZ1, SQUARE = 90, 124, 272, 192  # between the moat and the city's first towers there is a way round
WALL = dict(high=7.0, thick=2.2, grand=False, foot=-2.0, slits=12.0)
along(-CX, CZ1, -5, CZ1, **WALL)
along(5, CZ1, CX, CZ1, **WALL)
along(CX, CZ1, CX, CZ0, **WALL)
along(-CX, CZ0, -CX, SQUARE - 4, **WALL)
along(-CX, SQUARE + 4, -CX, CZ1, **WALL)
for x, z in ((-CX, CZ1), (CX, CZ1), (-CX, CZ0), (CX, CZ0), (-45, CZ1), (45, CZ1), (CX, 219), (CX, 165), (-CX, 150), (-CX, 232)):
    tower(x, z, 3.6, 10.5, 1.7 if z in (CZ1, CZ0) else None, -2, sides=18, grand=False, face=math.atan2(x, z - 190))


def gatetower(x, z, turn, wide, tall, high, half, deep):
    with at(x, z, turn):
        for s in (-1, 1):
            a, b = sorted((s * wide / 2, s * half))
            box('stone', a, b, -2, high, -deep, deep, 1.0, 'bt')
            solid(a, b, -2, high, -deep, deep)
        arch('stone', -wide / 2, wide / 2, high, -deep, deep, tall - wide / 2)
        solid(-half, half, tall, high + 3, -deep, deep)
        for t in around():
            hx, hz = (half, deep) if abs(t) != pi / 2 else (deep, half)
            box('block', -hx - 0.25, hx + 0.25, high - 0.4, high, hz - 0.02, hz + 0.25, 0.9, 'k')
            box('stone', -hx - 0.2, hx + 0.2, high, high + 0.9, hz - 0.3, hz + 0.2, 1.0, '')
            merlons('stone', -hx, hx, high + 0.9, hz - 0.3, hz + 0.2, 1.1, 0.8, 0.8)
        for s in (0, pi):
            with at(0, 0, s):
                window(0, high - 3.2, 1.2, 1.2, deep)
        with at(0, 0, 0, high):
            gable('tile', 2 * half - 1.6, 2 * deep - 1.6, 0.6, 5.2, 0.2, 0.2, (0.8, 0.56, 0.44), 'plaster', PLASTER[0])
        quad('paving', (-half, high + 0.02, deep), (half, high + 0.02, deep), (half, high + 0.02, -deep), (-half, high + 0.02, -deep))
        box('paving', -wide / 2, wide / 2, -1, 0.05, -deep, deep)
        for s in (-1, 1):
            spot('banner', s * (wide / 2 + half) / 2, deep + 0.2, high - 1.6)


gatetower(0, CZ1, 0, 5.0, 5.6, 12.5, 5.6, 4.0)
gatetower(-CX, SQUARE, -pi / 2, 3.6, 4.4, 10.0, 4.6, 3.0)

# where no house may stand: the main road, along the walls, the square, the streets
taken = [(-6, 6, 100, 290), (-CX - 3, CX + 3, 90, 119), (-CX, CX, CZ1 - 6, CZ1 + 9), (CX - 7, CX + 9, 90, 290), (-CX - 9, -CX + 7, 90, 290), (-17, 17, SQUARE - 17, SQUARE + 17)]
STREETS = [('z', 0, 120, 266), ('x', 230, -84, 84), ('x', 155, -84, 84), ('z', -53, 120, 264), ('z', 51, 120, 264)]
for kind, c, a, b in STREETS + [('x', SQUARE, -90, -46)]:
    taken.append((a, b, c - 3.5, c + 3.5) if kind == 'x' else (c - 3.5, c + 3.5, a, b))


def fits(x0, x1, z0, z1):
    if any(x0 < b and x1 > a and z0 < d and z1 > c for a, b, c, d in taken):
        return False
    taken.append((x0, x1, z0, z1))
    return True


with at(-33, SQUARE, pi / 2):  # the church on one side of the square
    hall(13, 27, 9.5, 18, 'block', 'slate', 5, 3.6)
    with at(-9.2, 9):
        steeple(3.2, 22, 38, 16, 'block')
taken.append((-48, -17, SQUARE - 9, SQUARE + 16))
with at(27, SQUARE, -pi / 2):  # the king's tax house on the other
    hall(14, 17, 8.5, 15.5, 'stone', 'tile', 3, 2.2)
taken.append((17, 38, SQUARE - 9, SQUARE + 14))
for s in (-1, 1):
    spot('banner', 18.35, SQUARE + s * 3.5, 7.6, -pi / 2)

count = 0
for kind, c, a, b in STREETS:
    for side in (-1, 1):
        q = a + 2
        while q < b - 5:
            w, d = 6.2 + 3.0 * rnd.random(), 8.0 + 3.2 * rnd.random()
            off = c + side * (4.4 + 0.7 * rnd.random() + d / 2)
            m = q + w / 2
            x, z, hx, hz = (m, off, w / 2, d / 2) if kind == 'x' else (off, m, d / 2, w / 2)
            if not fits(x - hx, x + hx, z - hz, z + hz):
                q += 1.0
                continue
            use(f'city{int((x + 90) // 60)}{int((z - 112) // 54)}')  # in parts, so that what is out of sight costs nothing
            with at(x, z, {('x', -1): 0, ('x', 1): pi, ('z', -1): pi / 2, ('z', 1): -pi / 2}[kind, side] + (rnd.random() - 0.5) * 0.04):
                house(w - 0.7, d - 0.7, rnd.choice([2, 2, 3, 3, 2, 1]), 100 + count, rnd.random() < 0.3)
                if rnd.random() < 0.5:
                    barrel(w / 2 - 0.9, d / 2 + 0.5)
                if rnd.random() < 0.3:
                    crate(-w / 2 + 1.0, d / 2 + 0.5, 0.7, rnd.random())
            count += 1
            q += w + (0.0 if rnd.random() < 0.72 else 2.6)
print('KING houses', count)
use('city11')
well(0, SQUARE)
for t, c in ((0.55, (0.75, 0.2, 0.17)), (1.25, (0.25, 0.42, 0.6)), (2.2, (0.45, 0.55, 0.25)), (3.75, (0.8, 0.55, 0.2)), (4.45, (0.6, 0.25, 0.4)), (5.5, (0.3, 0.45, 0.4))):
    x, z = math.sin(t) * 10.5, math.cos(t) * 10.5
    stall(x, SQUARE + z, t + pi, c)
    barrel(x * 1.24 + 1.0, SQUARE + z * 1.24)
cart(-12.5, SQUARE + 6.5, 1.0), cart(6.5, 256, 0.1), cart(-9.5, 137, 2.8)
for x, z in ((9.5, 262), (-9, 260), (8, 124), (-13, 121), (14, 120), (-60, 150), (58, 236)):
    crate(x, z, 0.9, rnd.random()), barrel(x + 1.1, z + 0.2)
hay(-83, 200), hay(-82, 203, 1.0), hay(82, 180)
for x, z in ((-4.6, 262), (4.6, 262), (-4.8, 205), (5.2, 179), (-5, 119), (5, 119), (-48.5, 192), (47, 150), (-57, 235), (55.5, 226)):  # lamps on posts
    s = 1 if x < 0 else -1
    box('timber', x - 0.07, x + 0.07, 0, 3.0, z - 0.07, z + 0.07, 0.75)
    beam('timber', (x, 2.85, z), (x + s * 0.5, 2.85, z), 0.07, 0.07, 0.75)
    pillar(x, z, 0.12, 0, 3, 'wood')
    spot('lamp', x + s * 0.42, z, 2.6)

# chests, watchmen and people
spot('chest', 30, SQUARE + 9.9)                # behind the tax house
spot('chest', -29, SQUARE - 9.6, 0, pi)        # in the churchyard
spot('chest', 60, 120.5)                       # the guards' store by the moat
spot('chest', 7.2, 119.5, 0, -0.6)             # the captain of the bridge keeps his here
spot('captain', 3, 121), spot('muster', 0, 128), spot('westgate', -CX - 14, SQUARE), spot('southgate', 0, CZ1 + 14)
spots['watch'] = [[3, 262, 3, 212], [-3, 172, -3, 124], [-80, 230, -8, 230], [8, 230, 80, 230], [-80, 155, -8, 155], [8, 155, 80, 155], [-53, 260, -53, 160], [51, 160, 51, 260], [20, 204, 36, 204], [-14, 180, -40, 180], [46, 116, 80, 116]]
spots['folk'] = [[-3, SQUARE + 5], [5, SQUARE - 5], [6, SQUARE + 6], [-7, SQUARE - 7], [-6, SQUARE + 7], [2, 246], [-2, 222], [3, 160], [-53, 200], [-50, 230], [51, 215], [30, 230], [-28, 155], [28, 155], [54, 155], [-2, 140], [-70, SQUARE], [-22, 230], [7, SQUARE - 1], [1, SQUARE + 9]]
spots['stroll'] = [[0, 262, 0, 214], [-50, 230, 48, 230], [51, 240, 51, 158], [-53, 162, -53, 250], [48, 155, -50, 155], [-86, SQUARE, -56, SQUARE], [2, 170, 2, 122]]


# ---------------------------------------------------------------- things that move; each about its own 0
def thing(name):
    use('thing-' + name)


thing('bridge')  # its hinge at 0, the leaf towards +z
for i in range(25):
    z = 0.1 + i * 0.5
    box('planks', -2.75, 2.75, -0.02, 0.1, z, z + 0.47, 0.75 + 0.35 * rnd.random(), '', 3)
for x in (-2.3, 0, 2.3):
    box('timber', x - 0.16, x + 0.16, -0.32, -0.02, 0, 12.6, 0.7, '')
for z in (2, 6, 10, 12.2):
    box('iron', -2.8, 2.8, 0.1, 0.13, z, z + 0.14, 0.6)
for name, w, h in (('port1', 6.0, 7.0), ('port2', 5.0, 6.0)):
    thing(name)
    n = int(w / 0.5)
    for i in range(n + 1):
        x = -w / 2 + i * w / n
        box('timber', x - 0.06, x + 0.06, 0.25, h, -0.06, 0.06, 0.6)
        for s in (-1, 1):
            quad('iron', (x - s * 0.06, 0.25, s * 0.06), (x - s * 0.01, 0, 0), (x + s * 0.01, 0, 0), (x + s * 0.06, 0.25, s * 0.06), 0.6)
    for i in range(int(h / 0.55)):
        box('iron', -w / 2, w / 2, 0.45 + i * 0.55, 0.54 + i * 0.55, -0.09, 0.09, 0.55, '')
thing('postern')  # its hinge at 0, the leaf towards +x
box('planks', 0, 1.96, 0.06, 2.9, -0.06, 0.06, 0.75, '')
for y in (0.4, 1.4, 2.4):
    box('iron', 0, 1.7, y, y + 0.12, -0.09, 0.09, 0.6, '')
thing('winch')
for s in (-1, 1):
    box('timber', s * 0.75 - 0.09, s * 0.75 + 0.09, 0, 1.25, -0.12, 0.12, 0.75, '')
    beam('timber', (s * 0.75, 0.1, 0.6), (s * 0.75, 1.0, 0.05), 0.1, 0.1, 0.75)
box('timber', -0.95, 0.95, 0, 0.12, -0.6, 0.6, 0.75, '')
thing('drum')  # turns about x
for r, x, m in ((0.2, 0.7, 'timber'), (0.25, 0.35, 'iron')):
    a = np.linspace(0, 2 * pi, 13)
    f = lambda t, x: (x, math.cos(t) * r, math.sin(t) * r)
    for p, q in zip(a, a[1:]):
        quad(m, f(q, -x), f(q, x), f(p, x), f(p, -x), 0.8)
for i in range(4):
    for x in (-0.95, 0.95):
        beam('timber', (x, 0, 0), (x, math.cos(i * pi / 2) * 0.75, math.sin(i * pi / 2) * 0.75), 0.07, 0.07, 0.95)
thing('chest')
box('planks', -0.5, 0.5, 0.05, 0.42, -0.3, 0.3, 0.95, 't', 1)
quad('gold', (-0.47, 0.34, 0.27), (0.47, 0.34, 0.27), (0.47, 0.37, -0.27), (-0.47, 0.37, -0.27), 1.0, 0.2)
for x in (-0.44, 0, 0.44):
    box('iron', x - 0.05, x + 0.05, 0.04, 0.42, -0.32, 0.32, 0.6, 't')
thing('lid')  # its hinge at 0, the lid towards +z
a = np.linspace(0, pi, 9)
for x0, x1, k, m, t in ((-0.5, 0.5, 1.0, 'planks', 0.95), (-0.49, -0.39, 1.07, 'iron', 0.6), (-0.05, 0.05, 1.07, 'iron', 0.6), (0.39, 0.49, 1.07, 'iron', 0.6)):
    f = lambda u, x: (x, math.sin(u) * 0.2 * k, 0.3 + math.cos(u) * 0.3 * k)
    for p, q in zip(a, a[1:]):
        both(m, f(p, x0), f(p, x1), f(q, x1), f(q, x0), tint=t, under=0.35)
        quad(m, (x1, 0, 0.29), (x1, 0, 0.31), f(p, x1), f(q, x1), t) if m == 'planks' else None
        quad(m, (x0, 0, 0.31), (x0, 0, 0.29), f(q, x0), f(p, x0), t) if m == 'planks' else None
box('iron', -0.07, 0.07, -0.12, 0.08, 0.58, 0.64, 0.7, '')


def carriage():
    """Two wheels go under it; it drives towards +z and its axle is over 0."""
    box('planks', -0.72, 0.72, 0.62, 0.72, -1.25, 1.15, 0.8, '')
    beam('timber', (-0.95, 0.62, 0), (0.95, 0.62, 0), 0.12, 0.12, 0.7)
    for s in (-0.42, 0.42):  # the horse goes between them
        beam('timber', (s, 0.66, 1.0), (s, 0.98, 3.75), 0.075, 0.075, 0.75)


RED = (0.85, 0.3, 0.26)
thing('chariot')
carriage()
for s in (-1, 1):
    x = s * 0.74
    box('planks', x - 0.04, x + 0.04, 0.7, 1.15, -1.25, 1.15, RED, '')
    box('gold', x - 0.06, x + 0.06, 1.15, 1.22, -1.25, 1.15, 0.9, '')
    both('planks', (x, 1.2, -0.2), (x, 1.2, 1.15), (x, 1.66, 1.15), (x, 1.22, -0.2), tint=RED, under=0.9)
box('planks', -0.78, 0.78, 0.7, 1.65, 1.1, 1.18, RED, '')
box('gold', -0.8, 0.8, 1.62, 1.72, 1.07, 1.21, 0.9, '')
thing('cage')
carriage()
for s in (-0.7, 0.7):
    for i in range(8):
        z = -1.2 + i * 2.3 / 7
        box('iron', s - 0.025, s + 0.025, 0.7, 2.3, z - 0.025, z + 0.025, 0.6, 'bt', 4)
    for y in (0.72, 1.5):
        box('iron', s - 0.04, s + 0.04, y, y + 0.07, -1.23, 1.13, 0.6, '')
for z in (-1.2, 1.1):
    for i in range(1, 5):
        x = -0.7 + i * 0.28
        box('iron', x - 0.025, x + 0.025, 0.7, 2.3, z - 0.025, z + 0.025, 0.6, 'bt', 4)
box('planks', -0.78, 0.78, 2.3, 2.38, -1.28, 1.18, 0.7, '')
thing('wheel')
with at(0, 0, pi / 2):
    wheel(0.62)
thing('halberd')  # held at 0, its point along +y
beam('timber', (0, -0.95, 0), (0, 1.15, 0), 0.034, 0.034, 0.9)
for q in (((0.02, 0.8), (0.2, 0.7), (0.26, 0.95), (0.02, 1.02)), ((-0.24, 0.9), (-0.02, 0.84), (-0.02, 1.0), (-0.2, 0.94)), ((-0.03, 1.1), (0.03, 1.1), (0.004, 1.5), (-0.004, 1.5))):
    quad('steel', *[(x, y, 0.012) for x, y in q])
    quad('steel', *[(x, y, -0.012) for x, y in q[::-1]])
box('iron', -0.03, 0.03, 0.78, 1.12, -0.03, 0.03, 0.6, '')

# ---------------------------------------------------------------- into Blender
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
materials = {}


def material(name):
    if name in materials:
        return materials[name]
    m = materials[name] = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    col = t.nodes.new('ShaderNodeVertexColor')
    col.layer_name = 'Color'
    b.inputs['Roughness'].default_value = 0.9
    if os.path.exists(f'{TEX}/{name}.png'):
        i, x, j, k = (t.nodes.new(f'ShaderNode{n}') for n in ('TexImage', 'Mix', 'TexImage', 'NormalMap'))
        i.image = bpy.data.images.load(f'{TEX}/{name}.png')
        x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
        x.inputs[0].default_value = 1
        t.links.new(i.outputs[0], x.inputs[6])
        t.links.new(col.outputs[0], x.inputs[7])
        t.links.new(x.outputs[2], b.inputs[0])
        j.image = bpy.data.images.load(f'{TEX}/{name}_n.png')
        j.image.colorspace_settings.name = 'Non-Color'
        t.links.new(j.outputs[0], k.inputs[1])
        t.links.new(k.outputs[0], b.inputs['Normal'])
    else:
        t.links.new(col.outputs[0], b.inputs[0])
    if name in ('gold', 'iron', 'steel'):
        b.inputs['Metallic'].default_value = 1
        b.inputs['Roughness'].default_value = 0.4
    return m


objects, total = [], 0
for (g, mat), patches in soups.items():
    P, UV, T, F2, base = [], [], [], [], 0
    for grid, uv, tint in patches:
        r, c = grid.shape[:2]
        i = np.arange(r * c).reshape(r, c) + base
        P.append(grid.reshape(-1, 3))
        UV.append(uv.reshape(-1, 2))
        T.append(np.repeat(tint[None], r * c, 0))
        F2.append(np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4))
        base += r * c
    P, UV, T, F2 = map(np.vstack, (P, UV, T, F2))
    me = bpy.data.meshes.new(f'{g}:{mat}')
    me.from_pydata(np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1).tolist(), [], F2.tolist())
    loops = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', loops)
    me.uv_layers.new(name='UVMap').uv.foreach_set('vector', UV[loops].astype(np.float32).ravel())
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.color_attributes.new('Color', 'FLOAT_COLOR', 'POINT')
    me.color_attributes.active_color_index = 0
    me.materials.append(material(mat))
    o = bpy.data.objects.new(f'{g}:{mat}', me)
    scene.collection.objects.link(o)
    objects.append((o, T, g))
    total += len(F2) * 2
print('KING triangles', total, 'objects', len(objects), 'boxes', len(boxes), 'rounds', len(rounds), 'floors', len(floors))

# ground with the moat in it, for the shade it throws up against the walls
gm, pts, fs = bpy.data.meshes.new('ground'), [], []
rings = [(93, 0), (98, -7.5), (106, -7.5), (111.5, 0), (420, 0)]
for q, y in rings:
    pts += [(-q, -q, y), (q, -q, y), (q, q, y), (-q, q, y)]
for i in range(len(rings) - 1):
    fs += [(i * 4 + j, i * 4 + 4 + j, i * 4 + 4 + (j + 1) % 4, i * 4 + (j + 1) % 4) for j in range(4)]
gm.from_pydata(pts, [], fs + [(0, 1, 2, 3)])
ground = bpy.data.objects.new('ground', gm)
scene.collection.objects.link(ground)
world = scene.world = bpy.data.worlds.new('w')
world.use_nodes = True
world.light_settings.distance = 7.0
# the things that move lie apart, so that they do not shade each other
names = list(dict.fromkeys(g for _, _, g in objects if g.startswith('thing-')))


def lay(step):
    for o, _, g in objects:
        if g in names:
            o.location = (names.index(g) * step, 700, 5)


lay(30)
bpy.ops.object.select_all(action='DESELECT')
for o, _, _ in objects:
    o.select_set(True)
bpy.context.view_layer.objects.active = objects[0][0]
scene.cycles.samples = 48
scene.render.bake.target = 'VERTEX_COLORS'
bpy.ops.object.bake(type='AO')
for o, T, g in objects:
    a = o.data.color_attributes['Color']
    c = np.empty(len(a.data) * 4, np.float32)
    a.data.foreach_get('color', c)
    c = c.reshape(-1, 4)
    ao = np.clip(c[:, :1], 0, 1) ** 0.85
    c[:, :3] = np.clip(T * (0.12 + 0.88 * ao), 0, 1)
    c[:, 3] = 1
    a.data.foreach_set('color', c.ravel())

if SHOW:
    bg = world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (0.55, 0.7, 1.0, 1)
    bg.inputs[1].default_value = 0.8
    lamp = bpy.data.lights.new('sun', 'SUN')
    lamp.energy, lamp.color, lamp.angle = 5.0, (1, 0.89, 0.74), 0.01
    sun = bpy.data.objects.new('sun', lamp)
    sun.rotation_mode = 'QUATERNION'
    sun.rotation_quaternion = Vector((-0.52, -0.47, 0.72)).to_track_quat('Z', 'Y')
    scene.collection.objects.link(sun)
    gm.materials.append(bpy.data.materials.new('grass'))
    gm.materials[0].use_nodes = True
    gm.materials[0].node_tree.nodes['Principled BSDF'].inputs[0].default_value = (0.09, 0.12, 0.035, 1)
    lay(4)
    for name, (x, y, z) in {'bridge': (0, 0.05, 93.1), 'port1': (0, 6, 90), 'port2': (0, 5, -1.5), 'postern': (84, 0, 31)}.items():
        for o, _, g in objects:
            if g == 'thing-' + name:
                o.location = (x, -z, y)
    scene.view_settings.view_transform = 'AgX'
    scene.render.resolution_x, scene.render.resolution_y = 1200, 675
    scene.cycles.samples, scene.cycles.use_denoising = 14, True
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.clip_end = 2000
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.rotation_mode = 'QUATERNION'
    P = lambda x, y, z: Vector((x, -z, y))
    for name, a, b, f in (('air', (-190, 130, 330), (0, 0, 60), 50), ('gate', (-3, 2.2, 150), (0, 13, 88), 62), ('ward', (12, 1.8, 72), (-6, 14, -30), 70), ('keep', (-14, 1.8, -12), (4, 17, -56), 80),
                          ('square', (-10, 1.7, 210), (12, 6, 180), 75), ('street', (2, 1.7, 258), (-1, 7, 190), 62), ('walk', (60, 15, 85.4), (10, 14, 84), 66), ('things', (38, 9, -716), (38, 5.5, -700), 80)):
        cam.location = P(*a)
        cam.rotation_quaternion = (P(*b) - P(*a)).to_track_quat('-Z', 'Y')
        cam.data.angle = math.radians(f)
        scene.render.filepath = f'{OUT}/{name}.png'
        bpy.ops.render.render(write_still=True)

# ---------------------------------------------------------------- files
bpy.ops.object.select_all(action='DESELECT')
for o, _, _ in objects:
    o.location = (0, 0, 0)
    o.select_set(True)
for name in list(materials):  # the app puts the pictures on
    plain = bpy.data.materials.new('plain')
    old = materials[name]
    old.name = name + '-shown'
    plain.name = name
    for o, _, _ in objects:
        if o.name.endswith(':' + name):
            o.data.materials[0] = plain
bpy.ops.export_scene.gltf(filepath=f'{OUT}/king.glb', export_format='GLB', use_selection=True, export_animations=False, export_yup=True, export_materials='EXPORT', export_vertex_color='ACTIVE', export_tangents=False)
json.dump(dict(half=S, city=[-CX, CX, CZ0, CZ1], boxes=boxes, rounds=rounds, floors=floors, spots=spots), open(f'{OUT}/king.json', 'w'), separators=(',', ':'))
print('KING done')
