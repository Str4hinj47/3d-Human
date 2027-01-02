"""elbow_field_check.py -- is the hinge field actually on every vertex in the band?

Prints, for the blend the exporter reads, the vertices whose forearm share differs most from
the field value f(u), with the numbers needed to see which rule owned them.

    BLEND=/home/user/work/evil_guard_rigged.blend SIDE=R blender --background --python elbow_field_check.py
"""
import os
import numpy as np
import bpy

BLEND = os.environ["BLEND"]
SIDE = os.environ.get("SIDE", "R")
BAND = (float(os.environ.get("BAND_UP", "-0.055")), float(os.environ.get("BAND_LO", "0.055")))
RADIUS = float(os.environ.get("RADIUS", "0.115"))

bpy.ops.wm.open_mainfile(filepath=BLEND)
ob = next(o for o in bpy.data.objects if o.type == "MESH")
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
me = ob.data
n = len(me.vertices)
P = np.empty(n * 3)
me.vertices.foreach_get("co", P)
P = P.reshape(-1, 3)
names = [g.name for g in ob.vertex_groups]
col = {nm: i for i, nm in enumerate(names)}
W = np.zeros((n, len(names)))
for v in me.vertices:
    for g in v.groups:
        W[v.index, g.group] = g.weight

b = rig.data.bones
e = np.array(b["forearm.%s" % SIDE].head_local)
s = np.array(b["upper_arm.%s" % SIDE].head_local)
w = np.array(b["hand.%s" % SIDE].head_local)
vUA = (e - s) / np.linalg.norm(e - s)
vFA = (w - e) / np.linalg.norm(w - e)
d = P - e
pu, pf = d @ vUA, d @ vFA
u = 0.5 * (pu + pf)
perp_u = np.linalg.norm(d - np.outer(pu, vUA), axis=1)
perp_f = np.linalg.norm(d - np.outer(pf, vFA), axis=1)
near = np.where(u < 0, perp_u, perp_f)


def ss(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


f = ss((u - BAND[0]) / (BAND[1] - BAND[0]))
fa = W[:, col["forearm.%s" % SIDE]]
hd = W[:, col["hand.%s" % SIDE]]
tot = W.sum(1)
armfrac = (W[:, col["upper_arm.%s" % SIDE]] + fa + hd) / np.maximum(tot, 1e-9)
band = (near < RADIUS) & (np.abs(u) < 0.10)
sel = np.flatnonzero(band)
err = np.abs(fa - f * (1 - hd))
print("== %s side %s | band verts %d | |forearm - field| median %.3f p90 %.3f max %.3f"
      % (os.path.basename(BLEND), SIDE, len(sel), np.median(err[sel]),
         np.percentile(err[sel], 90), err[sel].max()))
order = sel[np.argsort(-err[sel])][:8]
for i in order:
    top = [(names[c], W[i, c]) for c in np.argsort(-W[i])[:4] if W[i, c] > 0.01]
    print("  v%-6d %6.3f %6.3f %6.3f  u=%+.3f near=%.3f armfrac=%.2f | field f=%.2f | %s"
          % (i, P[i, 0], P[i, 1], P[i, 2], u[i], near[i], armfrac[i], f[i],
             ", ".join("%s %.3f" % t for t in top)))
q = np.percentile(err[sel], [50, 90, 99])
print("  share of band verts whose forearm differs from the field by >0.05: %.1f %%"
      % (100.0 * (err[sel] > 0.05).mean()))

# ---- worst per-edge weight difference in the band (what a tear actually needs) -----------
E = np.array([list(e.vertices) for e in me.edges], np.int64)
inb = band[E[:, 0]] & band[E[:, 1]]
a, b = E[inb, 0], E[inb, 1]
fa2 = fa - f * (1 - hd)
dfa = np.abs(fa2[a] - fa2[b])
up = W[:, col["upper_arm.%s" % SIDE]]
sh = W[:, col["shoulder.%s" % SIDE]]
dsh = np.abs(sh[a] - sh[b])
o = np.argsort(-dfa)[:5]
print("  worst |d forearm-share| over a band edge: median %.3f p99 %.3f max %.3f"
      % (np.median(dfa), np.percentile(dfa, 99), dfa.max()))
for k in o:
    print("    edge %d->%d  %.1f mm apart  u %+.3f/%+.3f  fa %.2f/%.2f  d=%.2f | sh %.2f/%.2f"
          % (a[k], b[k], np.linalg.norm(P[a[k]] - P[b[k]]) * 1000, u[a[k]], u[b[k]],
             fa2[a[k]], fa2[b[k]], dfa[k], sh[a[k]], sh[b[k]]))
print("  worst |d shoulder|: max %.3f" % dsh.max())
