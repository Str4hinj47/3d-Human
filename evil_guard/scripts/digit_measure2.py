"""Measure the digit chains from the surface and regenerate fingers.py.

Method, and why:
  * The knuckle row direction comes from the metacarpal plate (verts above
    PLATE_Z), with its z component removed -> ROW. The digits are laid out along it.
  * The digits that hang below the plate occupy a contiguous t range; the mass at the
    -t end never hangs below z=0.92, which is the thumb sticking out sideways. That
    split is read off a histogram instead of being assumed.
  * Each digit's chain comes from its own verts: TIP from the lowest slice, MCP from
    the slice just under the plate, PIP from the mid-height slice.
  * Thumb: it points away from the body, so its TIP is the -x end of its mass and its
    MCP is the +x end (anchoring on the wrist fails because the thenar mass reaches
    further up the hand than the tip reaches out).
  * Validation: a digit's verts must hug its own chain, and must not hug its
    neighbour's - if the split were wrong, both of those fail at once.
"""
import bpy, numpy as np

PLATE_Z = 0.945          # metacarpal plate / cuff starts here
HANG_Z = 0.915           # only digits reach this low (the thumb bottoms out at 0.924)
SRC = '/home/user/work/evil_guard_rigged.blend'
OUT = '/home/user/work/fingers.py'

bpy.ops.wm.open_mainfile(filepath=SRC)
me = next(o for o in bpy.data.objects if o.type == 'MESH').data
co = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', co)
co = co.reshape(-1, 3).astype(np.float64)

BOX = (co[:, 0] > 0.44) & (co[:, 0] < 0.60) & (co[:, 1] > -0.22) & (co[:, 1] < -0.01) \
      & (co[:, 2] > 0.83) & (co[:, 2] < 1.00)
P = co[np.where(BOX)[0]]
print(f"hand-region verts {len(P)}")

plate = P[P[:, 2] > PLATE_Z]
c0 = plate.mean(0)
_, sv, vt = np.linalg.svd(plate - c0, full_matrices=False)
ROW = np.array([vt[np.argmax(sv)][0], vt[np.argmax(sv)][1], 0.0])
if ROW[0] < 0:
    ROW = -ROW
ROW /= np.linalg.norm(ROW)
t = (P - c0) @ ROW
print(f"ROW {np.round(ROW,3)}  origin {np.round(c0,3)}  plate verts {len(plate)}")

t_hang = t[P[:, 2] < HANG_Z]
print(f"finger-hanging mass (z<{HANG_Z}): t {t_hang.min()*1000:+.1f}..{t_hang.max()*1000:+.1f} mm over {len(t_hang)} verts")
t_high = t[P[:, 2] >= PLATE_Z]
print(f"plate mass:   t {t_high.min()*1000:+.1f}..{t_high.max()*1000:+.1f} mm")

# the thumb/hand side ends where the hanging mass begins
FING_T0 = float(np.percentile(t_hang, 1))          # start of the finger span
FING_T1 = float(np.percentile(t_hang, 99))
THUMB_T = (float(t.min()), FING_T0)
edges = [FING_T0 + (FING_T1 - FING_T0) * k / 4.0 for k in range(5)]
NAMES = ['index', 'middle', 'ring', 'pinky']
print("finger t-bands (mm): " + ", ".join(f"{NAMES[k]} [{edges[k]*1000:+.1f},{edges[k+1]*1000:+.1f}]" for k in range(4)))
print(f"thumb t-band (mm): [{THUMB_T[0]*1000:+.1f},{THUMB_T[1]*1000:+.1f}]")

BANDW = 0.006          # allow a small overlap so the knuckle blend stays continuous


def polychain_d(Q, seg):
    d = []
    for k in range(len(seg) - 1):
        a, b = seg[k], seg[k + 1]
        ab = b - a
        u = np.clip((Q - a) @ ab / max(ab @ ab, 1e-12), 0, 1)
        d.append(np.linalg.norm(Q - (a + u[:, None] * ab), axis=1))
    return np.minimum.reduce(d) * 1000


def vert_chain(sel):
    """(MCP, PIP, TIP) from a digit's own verts, hanging below the plate."""
    Q = P[sel]
    zs = Q[:, 2]
    tip = Q[zs <= np.percentile(zs, 12)].mean(0)
    mcp = Q[zs >= np.percentile(zs, 88)].mean(0)
    midz = 0.5 * (mcp[2] + tip[2])
    pip = Q[np.abs(zs - midz) <= 0.010].mean(0)
    return mcp, pip, tip


def thumb_chain(sel):
    Q = P[sel]
    xs = Q[:, 0]
    tip = Q[xs <= np.percentile(xs, 8)].mean(0)
    mcp = Q[xs >= np.percentile(xs, 88)].mean(0)
    midx = 0.5 * (xs.min() + xs.max())
    pip = Q[np.abs(xs - midx) <= 0.009].mean(0)
    return mcp, pip, tip


res = {}
sel_thumb = (t < THUMB_T[0] + 1e-9) | ((t >= THUMB_T[0]) & (t < THUMB_T[1]))
# the protruding part of the thumb: below the plate line, above the wrist
sel_thumb = (t >= THUMB_T[0] - 1e-6) & (t < THUMB_T[1]) & (P[:, 2] < PLATE_Z) & (P[:, 2] > 0.895)
res['thumb'] = (THUMB_T, thumb_chain(sel_thumb), np.where(sel_thumb)[0])
for k, nm in enumerate(NAMES):
    sel = (t >= edges[k] - BANDW) & (t < edges[k + 1] + BANDW) & (P[:, 2] < HANG_Z)
    res[nm] = ((edges[k], edges[k + 1]), vert_chain(sel), np.where(sel)[0])

print(f"\n  digit   n     MCP(z)  TIP(z)  length  chain fit med/p95/max (mm)  bleed to neighbour")
order = ['thumb', 'index', 'middle', 'ring', 'pinky']
for nm in order:
    tb, (mcp, pip, tip), idx = res[nm]
    Q = P[idx]
    d = polychain_d(Q, [mcp, pip, tip])
    other = np.concatenate([res[o][2] for o in order if o != nm])
    nb = None
    for o in order:
        if o == nm:
            continue
        dd = polychain_d(P[idx], list(res[o][1]))
        nb = dd if nb is None else np.minimum(nb, dd)
    bleed = float((nb < d).mean()) * 100
    print(f"  {nm:7s} {len(Q):5d}  {mcp[2]:.3f}   {tip[2]:.3f}  {np.linalg.norm(tip-mcp):.3f}   "
          f"{np.median(d):5.1f}/{np.percentile(d,95):5.1f}/{d.max():5.1f}      {bleed:5.1f}%")

# hinge: perpendicular to the digit and to the direction of flexion (toward the grip)
HOLLOW = np.array([c0[0] - 0.030 * ROW[0], c0[1] - 0.030 * ROW[1], 0.930])
HINGE, CURLD = {}, {}
print("\n  digit   hinge axis (.L)      cos with ROW   flex direction")
for nm in order:
    tb, (mcp, pip, tip), idx = res[nm]
    axd = tip - mcp
    axd /= np.linalg.norm(axd)
    cv = HOLLOW - mcp
    cv = cv - np.dot(cv, axd) * axd
    cv /= max(np.linalg.norm(cv), 1e-9)
    h = np.cross(axd, cv)
    h /= max(np.linalg.norm(h), 1e-9)
    HINGE[nm], CURLD[nm] = h, cv
    print(f"  {nm:7s} {np.round(h,3)}      {abs(float(np.dot(h,ROW))):.2f}          {np.round(cv,2)}")


def f3(v, sgn=1.0):
    return f"({v[0]*sgn:+.4f}, {v[1]:+.4f}, {v[2]:+.4f})"


L = [f'"""Finger layout for the Evil Guard gauntlet, measured from the surface.',
     '',
     'Regenerated by digit_measure2.py. Coordinates are character-left; mirror x for .R.',
     '',
     f'The metacarpal plate (z > {PLATE_Z}) is the cuff, not digits. Digits are laid out',
     f'along ROW (the plate\'s wide axis, {tuple(np.round(ROW, 3))}); the second field of each',
     'entry is that digit\'s band along ROW, because a constant-y window cuts several',
     'digits at once - that is exactly what made the first table wrong (its thumb chain',
     'landed inside the index finger, 132 mm from the real thumb tip).',
     '"""',
     '',
     f'ROW_ORIGIN = {f3(c0)}',
     f'ROW_AXIS = ({ROW[0]:+.4f}, {ROW[1]:+.4f}, {ROW[2]:+.4f})',
     f'PLATE_Z = {PLATE_Z}',
     f'FINGER_TOP = {PLATE_Z}          # at/above this a vert is plate/cuff, not digit',
     'FINGER_INNER_X = 0.4420',
     f'THUMB_T = ({THUMB_T[0]:+.4f}, {THUMB_T[1]:+.4f})',
     '',
     'DIGITS = [',
     '    # name      band along ROW (m)   MCP                     PIP                     TIP']
for nm in order:
    tb, (mcp, pip, tip), idx = res[nm]
    L.append(f'    ("{nm}", ({tb[0]:+.4f}, {tb[1]:+.4f}), {f3(mcp)}, {f3(pip)}, {f3(tip)}),')
L.append(']')
L.append('')
L.append('# Hinge (roll) axis per digit: perpendicular to the digit and to the direction of')
L.append('# flexion, so rotating about it folds the tip toward the grip instead of swinging')
L.append('# it sideways. .R mirrors as (hx, -hy, -hz).')
L.append('HINGE = {')
for nm in order:
    h = HINGE[nm]
    L.append(f'    "{nm}": ({h[0]:+.4f}, {h[1]:+.4f}, {h[2]:+.4f}),')
L.append('}')
open(OUT, 'w').write("\n".join(L) + open('/home/user/work/fingers_tail.txt').read())
print(f"\nwrote {OUT}")
