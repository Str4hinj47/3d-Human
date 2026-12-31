"""Build the fighter asset: rigged human + hair, hand wraps and simulated shorts.

Pipeline (all in one Blender session):
  1. Load assets/human_male_rigged_with_hair.glb, strip demo NLA tracks (keep Walk).
  2. Bake the combat clips from CMU BVH via scripts/retarget_combat.py (aim FK).
  3. Build garments fitted to the body:
       - hand wraps: rigid bands skinned to forearm/hand bones (no sim)
       - shorts: cloth-simulated (Blender cloth, see docs/cloth_research.md)
  4. Per clip: run the cloth sim sequentially (settle frames first), record
     simulated vertices, un-skin the deltas (glTF applies morphs BEFORE skinning),
     store one shape key per frame keyed into a shape-key action whose NLA track
     name matches the armature clip (the glTF exporter merges same-named tracks
     across objects into one glTF animation).
  5. Remove sim objects, export GLB (morphs + NLA tracks, used clips only).

Run:  tools/blender --background --factory-startup --python scripts/build_fighter.py -- \
        [--rig PATH] [--spec PATH] [--out PATH] [--only CLIP] [--settle N] [--quality N]
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import bpy
from mathutils import Matrix, Vector

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import retarget_combat as rc  # noqa: E402

SETTLE = 8
QUALITY = 10
COLLIDER_RATIO = 0.04

# ---------------------------------------------------------------- helpers
def verts_armature_space(obj, arm):
    M = arm.matrix_world.inverted() @ obj.matrix_world
    return np.array([tuple(M @ v.co) for v in obj.data.vertices], dtype=np.float64)


def fit_radius(body_verts, origin, axis, t, half_h, side=None, clearance=0.02, floor=0.05,
               max_abs_x=None):
    """Fit a garment ring radius against the body at param t along (origin, axis)."""
    p = origin + axis * t
    rel = body_verts - p
    along = rel @ axis
    slab = np.abs(along) < half_h
    if not slab.any():
        return floor
    cand = body_verts[slab]
    if max_abs_x is not None:
        cand = cand[np.abs(cand[:, 0]) <= max_abs_x]
        if len(cand) < 20:
            return floor
    if side is not None:
        keep = (cand[:, 0] - p[0]) * side > -0.03
        cand = cand[keep]
        if len(cand) < 20:
            return floor
    rel = cand - p
    rad = rel - np.outer(rel @ axis, axis)
    r = np.linalg.norm(rad, axis=1)
    r = r[r > 1e-4]
    if len(r) == 0:
        return floor
    return max(floor, float(np.quantile(r, 0.985)) + clearance)


def ring_points(origin, axis, t, rx, ry, segs, up_hint=Vector((0, 0, 1))):
    p = origin + axis * t
    a = axis.normalized()
    ref = up_hint if abs(a.dot(up_hint)) < 0.9 else Vector((1, 0, 0))
    e1 = a.cross(ref).normalized()
    e2 = a.cross(e1).normalized()
    return [p + e1 * (rx * math.cos(2 * math.pi * i / segs)) + e2 * (ry * math.sin(2 * math.pi * i / segs))
            for i in range(segs)]


def append_tube(verts, faces, rings):
    """Append rings (equal length) plus connecting quads. Returns (start, per_ring, n_rings)."""
    start = len(verts)
    n = len(rings[0])
    for ring in rings:
        verts.extend([tuple(v) for v in ring])
    for ri in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((start + ri * n + i, start + ri * n + j,
                          start + (ri + 1) * n + j, start + (ri + 1) * n + i))
    return start, n, len(rings)


def make_obj(name, verts, faces, mat, arm):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([Vector(v) for v in verts], [], faces)
    mesh.validate()
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        ob.data.materials.append(mat)
    ob.parent = arm
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    mod.use_vertex_groups = True
    return ob


def assign_groups(ob, weights_by_vert):
    """weights_by_vert: list of {group_name: weight} per vertex (order = mesh verts)."""
    names = sorted({g for w in weights_by_vert for g in w})
    for gname in names:
        if gname not in ob.vertex_groups:
            ob.vertex_groups.new(name=gname)
    for i, wmap in enumerate(weights_by_vert):
        for gname, w in wmap.items():
            ob.vertex_groups[gname].add([i], w, "REPLACE")


def seg_dist(points, a, b):
    a, b = np.asarray(a), np.asarray(b)
    ab = b - a
    L2 = ab @ ab
    t = np.clip((points - a) @ ab / max(L2, 1e-9), 0.0, 1.0)
    proj = a + np.outer(t, ab)
    return np.linalg.norm(points - proj, axis=1)


def fit_segment_radius(body_verts, a, b, clearance=0.006, floor=0.032, near=0.14):
    """Radius that hugs the limb: q90 distance-to-segment over body verts that
    are actually NEAR the segment.  The old slab fit caught torso verts on the
    arm side and returned ~2x the limb radius (fat floating tubes)."""
    d = seg_dist(body_verts, np.asarray(a), np.asarray(b))
    m = d < near
    if int(m.sum()) < 10:
        return floor
    return max(floor, float(np.quantile(d[m], 0.90)) + clearance)


def fit_ring_radius(body_verts, center, axis, probe=0.09, clearance=0.008, floor=0.032):
    """Limb radius AT one ring: q95 perpendicular distance to the limb axis over
    body verts within `probe` of the ring center.  Ring-local sampling keeps
    torso verts out (they are >0.14 m from mid-forearm centers), so wrap bands
    hug the arm (r ~ 0.05-0.06) instead of sweeping the whole upper body."""
    center = np.asarray(center)
    axis = np.asarray(axis, dtype=np.float64)
    axis = axis / max(float(np.linalg.norm(axis)), 1e-9)
    rel = body_verts - center
    near = np.linalg.norm(rel, axis=1) < probe
    if int(near.sum()) < 8:
        return floor
    perp = rel[near] - np.outer(rel[near] @ axis, axis)
    r = np.linalg.norm(perp, axis=1)
    r = r[r > 1e-4]
    if len(r) == 0:
        return floor
    return max(floor, float(np.quantile(r, 0.95)) + clearance)


def bone_seg(arm, name):
    pb = arm.pose.bones[name]
    return np.array(pb.bone.head_local), np.array(pb.bone.tail_local)


# ---------------------------------------------------------------- garments
def build_wraps(arm, body_verts, mats):
    for side in ("L", "R"):
        fo_h, fo_t = bone_seg(arm, f"forearm.{side}")
        ha_h, ha_t = bone_seg(arm, f"hand.{side}")
        u_fo = Vector((fo_t - fo_h)).normalized()
        u_ha = Vector((ha_t - ha_h)).normalized()
        sgn = 1 if side == "L" else -1
        verts, faces, vw = [], [], []
        segs = 16
        # forearm band: 42% .. wrist (5 rings), radius from limb-proximity fit
        fo_len = float(np.linalg.norm(fo_t - fo_h))
        ha_len = float(np.linalg.norm(ha_t - ha_h))
        # NOTE: ring_points takes DISTANCE along the axis (meters), not a
        # fraction of the bone length -- the original build passed fractions,
        # placing rings 0.42-1.0 m past the elbow (long tubes off the arm).
        rings = []
        band_start = None
        for k in range(5):
            t = 0.42 + (1.0 - 0.42) * k / 4
            dist = t * fo_len
            c = np.array(fo_h) + np.array(u_fo) * dist
            r = fit_ring_radius(body_verts, c, u_fo, clearance=0.008, floor=0.032)
            rings.append(ring_points(Vector(fo_h), u_fo, dist, r, r * 0.94, segs))
        start_idx, _, _ = append_tube(verts, faces, rings)
        # cap the elbow-end ring (open cylinder ends show as black holes)
        verts.append(tuple(np.mean(np.array(rings[0]), axis=0)))
        c_idx = len(verts) - 1
        n0 = start_idx
        for i in range(segs):
            j = (i + 1) % segs
            faces.append((c_idx, n0 + j, n0 + i))
        for _ in range(5 * segs):
            vw.append({f"forearm.{side}": 1.0})
        vw.append({f"forearm.{side}": 1.0})
        # wrist/hand band (3 rings over the fist)
        rings = []
        for k in range(3):
            t = -0.12 + 0.85 * k / 2
            dist = t * ha_len
            c = np.array(ha_h) + np.array(u_ha) * dist
            r = fit_ring_radius(body_verts, c, u_ha, clearance=0.005, floor=0.03)
            rings.append(ring_points(Vector(ha_h), u_ha, dist, r, r * 0.95, segs))
        hstart, _, _ = append_tube(verts, faces, rings)
        # cap the knuckle-end ring
        verts.append(tuple(np.mean(np.array(rings[-1]), axis=0)))
        hc_idx = len(verts) - 1
        nlast = hstart + 2 * segs
        for i in range(segs):
            j = (i + 1) % segs
            faces.append((hc_idx, nlast + i, nlast + j))
        for _ in range(3 * segs):
            vw.append({f"hand.{side}": 1.0})
        vw.append({f"hand.{side}": 1.0})
        ob = make_obj(f"Wrap_{side}", verts, faces, mats["wrap"], arm)
        assign_groups(ob, vw)
    return None


def build_shorts(arm, body_verts, mats):
    """One continuous cloth island: waistband tube (32 segs) down to the hip
    line, a crotch panel closing the bottom ring, and two leg sleeves that
    hang from SHARED verts of that ring's halves (no disconnected islands --
    separate islands flew off the thighs during kicks).  Ring columns carry
    their azimuth down the leg, so the pelvis->leg seam has no twist."""
    hi_h, hi_t = bone_seg(arm, "hips")
    tl_h, tl_t = bone_seg(arm, "thigh.L")
    tr_h, tr_t = bone_seg(arm, "thigh.R")

    segs = 32
    origin = Vector((0.0, -0.005, 0.0))
    up = Vector((0, 0, 1))
    z_rows = [1.00, 0.962, 0.905, 0.835, 0.775]
    pin_pelvis = [1.0, 0.85, 0.65, 0.45, 0.30]
    pin_ring = 0.30                     # shared pelvis-bottom / leg-top row
    pin_legs = [0.25, 0.15, 0.10, 0.06] # rows below the shared ring (firmer hem)

    verts, faces, vw = [], [], []

    # pelvis tube (fitted radii; elliptical depth 0.8x; arms excluded from fit)
    pel_rings = []
    for k, z in enumerate(z_rows):
        r = fit_radius(body_verts, origin, up, z, 0.035, clearance=0.02, floor=0.12,
                       max_abs_x=0.24)
        pel_rings.append(ring_points(origin, up, z, r, r * 0.80, segs))
    append_tube(verts, faces, pel_rings)
    for k in range(len(z_rows)):
        for _ in range(segs):
            vw.append({"Pin": pin_pelvis[k]})

    bottom_start = len(verts) - segs          # ring verts at z=0.775 (shared)
    bottom_ring = pel_rings[-1]

    # NOTE: no crotch fan.  A closed panel here blocks the thigh collider
    # during kick chambers (fabric shoved 0.3-0.5 m up the leg).  The leg
    # openings are real; both sleeves share ring columns 0/16 so the island
    # stays closed at the front/back meridians.

    # leg sleeves: rings hang from SHARED bottom-ring verts (columns 16..32 /
    # 0..16 wrap, so both sleeves meet at the front/back meridians and the
    # garment is one closed island).  Columns carry their azimuth down the
    # leg, so the pelvis->leg seam has no twist.
    leg_rows = len(pin_legs)
    for side, th, tt, lo, hi in (("L", tl_h, tl_t, 16, segs + 1), ("R", tr_h, tr_t, 0, 17)):
        sgn = 1 if side == "L" else -1
        u = Vector((tt - th)).normalized()
        idxs = [i % segs for i in range(lo, hi)]   # 17 columns (wrap-around)

        def thigh_center(t):
            return Vector(th) + u * t

        # azimuth directions projected perpendicular to the thigh axis
        dirs = []
        for i in idxs:
            d = Vector(bottom_ring[i]) - thigh_center(0.0)
            d = d - u * d.dot(u)
            if d.length < 1e-5:
                d = Vector((-sgn * 0.3, 0.0, -1.0))
            dirs.append(d.normalized())
        z_top = 0.775
        z_bot = 0.55
        t_top = (th[2] - z_top) / max(abs(u[2]), 1e-6)
        t_bot = (th[2] - z_bot) / max(abs(u[2]), 1e-6)
        row_starts = []
        for k in range(1, leg_rows + 1):
            t = t_top + (t_bot - t_top) * k / leg_rows
            half_h = max(abs(t_bot - t_top) / (2 * leg_rows), 0.02)
            # max_abs_x excludes the A-pose arms from the slab: at sleeve
            # heights they sit at |x| 0.3-0.47 and would inflate the q98
            # radius to ~0.30 (thigh is ~0.09)
            r = fit_radius(body_verts, Vector(th), u, t, half_h, side=sgn,
                           clearance=0.015, floor=0.095, max_abs_x=0.24)
            ct = thigh_center(t)
            row_starts.append(len(verts))
            verts.extend([tuple(ct + d * r) for d in dirs])
            for _ in idxs:
                vw.append({"Pin": pin_legs[k - 1]})
        # quads: shared ring -> row 1 -> ... -> row 4
        for k in range(leg_rows):
            above = ([bottom_start + i for i in idxs] if k == 0
                     else [row_starts[k - 1] + jj for jj in range(len(idxs))])
            s0 = row_starts[k]
            for jj in range(len(idxs) - 1):
                faces.append((above[jj], above[jj + 1], s0 + jj + 1, s0 + jj))

    ob = make_obj("Shorts", verts, faces, mats["shorts"], arm)

    # skin weights: pelvis blends hips/thighs by distance; legs follow their thigh
    P = np.array(verts)
    hi_d = seg_dist(P, hi_h, hi_t)
    tl_d = seg_dist(P, tl_h, tl_t)
    tr_d = seg_dist(P, tr_h, tr_t)
    for i in range(len(P)):
        x = P[i][0]
        d_hips, d_same = hi_d[i], (tl_d[i] if x >= 0 else tr_d[i])
        d_opp = tr_d[i] if x >= 0 else tl_d[i]
        w = np.power(np.array([d_hips, d_same, d_opp]) + 1e-4, -3.0)
        if d_same < d_hips * 0.85:      # near the leg: let the thigh own it
            w = np.array([0.15, 0.85, 0.0])
        w = w / w.sum()
        side_group = "thigh.L" if x >= 0 else "thigh.R"
        other_group = "thigh.R" if x >= 0 else "thigh.L"
        vw[i] = {"Pin": vw[i].get("Pin", 0.0), "hips": float(w[0]),
                 side_group: float(w[1]), other_group: 0.0}
    assign_groups(ob, vw)
    return ob


# ---------------------------------------------------------------- cloth bake
def skin_rot_matrices(arm, bone_names):
    out = {}
    for name in bone_names:
        pb = arm.pose.bones[name]
        S = pb.matrix @ pb.bone.matrix_local.inverted()
        out[name] = np.array(S.to_3x3())
    return out


def build_weight_matrix(ob, bone_names):
    idx = {name: i for i, name in enumerate(bone_names)}
    V = len(ob.data.vertices)
    W = np.zeros((V, len(bone_names)))
    name_by_index = {vg.index: vg.name for vg in ob.vertex_groups}
    for v in ob.data.vertices:
        for el in v.groups:
            gname = name_by_index.get(el.group)
            if gname in idx:
                W[v.index, idx[gname]] += el.weight
    return W


def eval_mesh_verts(ob, dg):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    out = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", out)
    ev.to_mesh_clear()
    return out.reshape(-1, 3)


def add_cloth_modifier(shorts, quality):
    """(Re)create the Cloth modifier.  A fresh modifier resets the sim state, so
    each clip starts from a clean cache.  NEVER touch cm.point_cache: setting
    frame_start/frame_end freezes the cloth sim entirely in bpy 5.0.1 headless
    (verified by bisect, 2025-12); the default cache (1..250) simulates fine."""
    old = shorts.modifiers.get("Cloth")
    if old is not None:
        shorts.modifiers.remove(old)
    cm = shorts.modifiers.new("Cloth", "CLOTH")
    st = cm.settings
    st.quality = quality
    st.mass = 0.3
    st.tension_stiffness = 15
    st.compression_stiffness = 15
    st.shear_stiffness = 15
    st.bending_stiffness = 1.0
    st.tension_damping = 5
    st.compression_damping = 5
    st.shear_damping = 5
    st.air_damping = 1.0
    st.pin_stiffness = 1.0
    st.vertex_group_mass = "Pin"      # RNA "Pin Vertex Group" (docs/cloth_research.md)
    st.use_dynamic_mesh = True
    cs = cm.collision_settings
    cs.use_collision = True
    cs.distance_min = 0.02
    cs.collision_quality = 4
    cs.friction = 0.1          # near-zero: the thigh must SLIDE through the
                               # sleeve during kicks; default friction 5 grips
                               # the fabric and drags the hem to the waist
    cs.use_self_collision = False
    return cm


def action_fcurves(action):
    """Blender 5 layered actions: fcurves live in layer strip channelbags."""
    out = []
    for layer in action.layers:
        for strip in layer.strips:
            for chb in strip.channelbags:
                out.extend(chb.fcurves)
    return out


def shift_action(action, dt):
    for fc in action_fcurves(action):
        for kp in fc.keyframe_points:
            kp.co.x += dt
            kp.handle_left.x += dt
            kp.handle_right.x += dt


def bake_cloth(arm, shorts, skin_only, clip_names, settle=SETTLE, quality=QUALITY):
    """Two passes.  Pass 1 (per clip): hold the first pose for `settle` frames
    (active-action extrapolation), run the cloth sim strictly sequentially from
    frame 1 and record simulated + skin-only vertices in memory.  Pass 2 (after
    ALL sims): create one shape key per frame with an explicit 0 -> 1 -> 0
    fcurve.

    The order is load-bearing: adding shape keys to the mesh freezes the cloth
    sim (observed twice: mid-bake with keys added during the sim, and on
    reload when keys already existed), so every sim runs on the key-less mesh
    and keys are only built once no sim remains."""
    scene = bpy.context.scene
    bone_names = ["hips", "thigh.L", "thigh.R", "shin.L", "shin.R",
                  "spine", "spine1", "chest", "foot.L", "foot.R"]
    Wmat = build_weight_matrix(shorts, bone_names)
    basis = np.empty(len(shorts.data.vertices) * 3, dtype=np.float64)
    shorts.data.vertices.foreach_get("co", basis)
    basis = basis.reshape(-1, 3)
    rec_all = {}
    report = []

    # ---- pass 1: simulate every clip on the key-less mesh ----
    for clip in clip_names:
        action = bpy.data.actions[clip]
        shift_action(action, settle)            # keys 1..N -> 1+settle..N+settle
        for trk in arm.animation_data.nla_tracks:
            if trk.name == clip and trk.strips:
                st_ = trk.strips[0]
                st_.frame_start = 1 + settle
                st_.action_frame_start = 1 + settle
                st_.action_frame_end = int(round(action.frame_range[1]))
            trk.mute = True                     # only the active action drives the sim
        arm.animation_data.action = action      # extrapolation holds pose 1..settle
        total = int(round(action.frame_range[1]))
        if total > 248:
            print(f"  WARN {clip}: frames {total} > default cloth cache end 250", flush=True)
        add_cloth_modifier(shorts, quality)     # fresh sim state for this clip

        rec = {}
        for f in range(1, total + 1):           # strictly sequential from frame 1
            scene.frame_set(f)
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            sim = eval_mesh_verts(shorts, dg)
            sk0 = eval_mesh_verts(skin_only, dg)
            S = skin_rot_matrices(arm, bone_names)
            if f >= 1 + settle:
                rec[f] = (sim, sk0, S)
            if f % 25 == 0:
                print(f"  cloth {clip} frame {f}/{total}", flush=True)
        moved = max(float(np.abs(rec[f][0] - rec[f - 1][0]).max())
                    for f in sorted(rec) if f - 1 in rec)
        if moved < 1e-3:
            print(f"  WARN {clip}: sim did not advance (max frame delta {moved:.6f} m)", flush=True)
        rec_all[clip] = (rec, total)
        arm.animation_data.action = None

    # ---- pass 2: shape keys + fcurves (no sim left to disturb) ----
    if shorts.data.shape_keys is None:
        shorts.shape_key_add(name="Basis", from_mix=False)
    key = shorts.data.shape_keys
    sk_ad = key.animation_data_create()
    for clip in clip_names:
        rec, total = rec_all[clip]
        sk_action = bpy.data.actions.new(f"CLOTH_{clip}")
        sk_ad.action = sk_action

        stats = []
        for f, (sim, sk0, S) in sorted(rec.items()):
            Rv = np.einsum("vb,bij->vij", Wmat, np.stack([S[b] for b in bone_names]))
            det = np.linalg.det(Rv)
            inv = np.linalg.inv(Rv) if np.min(np.abs(det)) > 1e-6 else np.linalg.pinv(Rv)
            dpost = sim - sk0
            dpre = np.einsum("vij,vj->vi", inv, dpost)
            name = f"cloth_{clip}_{f:04d}"
            kb = key.key_blocks.get(name)
            if kb is None:
                kb = shorts.shape_key_add(name=name, from_mix=False)
                kb.relative_key = key.key_blocks[0]
            kb.data.foreach_set("co", (basis + dpre).reshape(-1))
            # keyframe_insert snapshots the key block's CURRENT value, so set
            # it before each insert: 0 -> 1 -> 0 triangle around frame f.
            kb.value = 0.0
            kb.keyframe_insert(data_path="value", frame=f - 0.5)
            kb.value = 1.0
            kb.keyframe_insert(data_path="value", frame=float(f))
            kb.value = 0.0
            kb.keyframe_insert(data_path="value", frame=f + 0.5)
            kb.value = 0.0
            stats.append((float(np.abs(dpost).max()), float(np.abs(dpost).mean())))
        # The strip MUST be configured after the keys exist: on an empty action
        # Blender derives a wrong action-frame mapping (shifted by -settle) and
        # the strip also needs its action slot bound, or NLA evaluates nothing
        # and the exported weights stay 0.
        track = sk_ad.nla_tracks.new()
        track.name = clip
        strip = track.strips.new(f"CLOTH_{clip}", 1 + settle, sk_action)
        strip.frame_start = 1 + settle
        strip.action_frame_start = 1 + settle
        strip.action_frame_end = total
        strip.frame_end = total
        if sk_action.slots:
            strip.action_slot = sk_action.slots[0]
        mx = max(m for m, _ in stats)
        avg = sum(a for _, a in stats) / len(stats)
        report.append({"clip": clip, "frames": len(stats),
                       "max_delta_mm": round(mx * 1000, 1), "avg_delta_mm": round(avg * 1000, 1)})
        sk_ad.action = None
    for trk in arm.animation_data.nla_tracks:
        trk.mute = False                        # everything must play at export time
    scene.frame_set(1)
    return report


# ---------------------------------------------------------------- glb post
def normalize_glb_times(path, skip=frozenset()):
    """Clips are baked at frames 1+settle..N+settle (settle pre-roll needs the
    sim to start at frame 1), so exported animation times begin at settle/30 s.
    Shift every animation's input times so it starts at 0 -- otherwise three.js
    holds the first pose for settle/30 s and combat_data hit timings desync."""
    import json as _json
    import struct as _struct
    data = open(path, "rb").read()
    clen, = _struct.unpack("<I", data[12:16])
    js = _json.loads(data[20:20 + clen])
    bin_hdr = 20 + clen
    blen, = _struct.unpack("<I", data[bin_hdr:bin_hdr + 4])
    bin_data = bytearray(data[bin_hdr + 8:bin_hdr + 8 + blen])
    shifts = {}
    for an in js["animations"]:
        inputs = {an["samplers"][c["sampler"]]["input"] for c in an["channels"]}
        shift = min(js["accessors"][i]["min"][0] for i in inputs)
        shifts[an["name"]] = shift
    use = {}
    for an in js["animations"]:
        shift = shifts[an["name"]]
        if an["name"] in skip or shift == 0:
            continue
        for c in an["channels"]:
            use.setdefault(an["samplers"][c["sampler"]]["input"], shift)
    for idx, shift in use.items():
        acc = js["accessors"][idx]
        bv = js["bufferViews"][acc["bufferView"]]
        off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        n = acc["count"]
        vals = [v - shift for v in _struct.unpack_from(f"<{n}f", bin_data, off)]
        _struct.pack_into(f"<{n}f", bin_data, off, *vals)
        acc["min"][0] -= shift
        acc["max"][0] -= shift
    new_bin = bytes(bin_data)
    new_js = _json.dumps(js, separators=(",", ":")).encode()
    pad = (4 - len(new_js) % 4) % 4
    new_js += b" " * pad
    total = 12 + 8 + len(new_js) + 8 + len(new_bin)
    out = (b"glTF" + _struct.pack("<III", 2, total, len(new_js)) + b"JSON" + new_js
           + _struct.pack("<I4s", len(new_bin), b"BIN\x00") + new_bin)
    open(path, "wb").write(out)
    print(f"GLB times normalized (skip={sorted(skip)})", flush=True)


# ---------------------------------------------------------------- main
def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--rig", default=str(REPO / "assets" / "human_male_rigged_with_hair.glb"))
    p.add_argument("--spec", default=str(REPO / "assets" / "combat_spec.json"))
    p.add_argument("--out", default=str(REPO / "assets" / "human_male_combat.glb"))
    p.add_argument("--only", default=None, help="bake a single clip (test mode)")
    p.add_argument("--settle", type=int, default=SETTLE)
    p.add_argument("--quality", type=int, default=QUALITY)
    p.add_argument("--keep-tracks", default="Walk")
    p.add_argument("--save-blend", default=None, help="debug: save the scene to this .blend")
    args = p.parse_args(argv)

    arm = rc.load_rig(args.rig)
    keep = {t.strip() for t in args.keep_tracks.split(",") if t.strip()}
    if arm.animation_data is not None:
        arm.animation_data.action = None
        for trk in list(arm.animation_data.nla_tracks):
            if trk.name in keep:
                trk.mute = False
            else:
                arm.animation_data.nla_tracks.remove(trk)

    specs = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    if args.only:
        specs = [s for s in specs if s["clip"] in {c.strip() for c in args.only.split(",")}]
    baked = []
    for s in specs:
        baked.append(rc.retarget_clip(
            arm, s["bvh"], s["clip"], int(s["start"]), int(s["end"]), int(s["fps"]),
            root_mode=s.get("root_mode", "vertical"), mirror=bool(s.get("mirror", False)),
            fist=float(s.get("fist", 0.8)), scale_mode=s.get("scale_mode", "hip"),
            frame_step=int(s.get("step", 1)), ground=bool(s.get("ground", True)),
            yaw=s.get("yaw", "auto"),
        ))
    print("BAKED", json.dumps([b["clip"] for b in baked]), flush=True)

    # --- body mesh + collider -------------------------------------------
    def is_body(o):
        nm = (o.name + " ".join(m.name for m in o.data.materials)).lower()
        return not any(t in nm for t in ("hair", "brow", "lash", "eye"))

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and is_body(o)]
    body = max(meshes, key=lambda o: len(o.data.vertices))
    print("BODY", body.name, len(body.data.vertices), flush=True)
    body_verts = verts_armature_space(body, arm)

    col_mesh = body.data.copy()
    col_mesh.name = "FighterCollider"
    collider = bpy.data.objects.new("FighterCollider", col_mesh)
    bpy.context.scene.collection.objects.link(collider)
    collider.parent = arm
    m_arm = collider.modifiers.new("Armature", "ARMATURE")
    m_arm.object = arm
    dec = collider.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = COLLIDER_RATIO
    collider.modifiers.new("Collision", "COLLISION")
    collider.hide_render = True

    # --- garments --------------------------------------------------------
    mats = {
        "shorts": bpy.data.materials.new("MAT_Short"),
        "wrap": bpy.data.materials.new("MAT_HandWrap"),
    }
    bsdf = mats["shorts"].node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.045, 0.06, 0.11, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    bw = mats["wrap"].node_tree.nodes["Principled BSDF"]
    bw.inputs["Base Color"].default_value = (0.82, 0.80, 0.76, 1.0)
    bw.inputs["Roughness"].default_value = 0.92
    mats["shorts"].use_backface_culling = False   # glTF doubleSided (open cloth edges)
    mats["wrap"].use_backface_culling = False

    build_wraps(arm, body_verts, mats)
    shorts = build_shorts(arm, body_verts, mats)
    print("SHORTS verts", len(shorts.data.vertices), flush=True)

    # skin-only duplicate for delta measurement (armature deformation w/o cloth)
    so_mesh = shorts.data.copy()
    so_mesh.name = "ShortsSkinOnly"
    skin_only = bpy.data.objects.new("ShortsSkinOnly", so_mesh)
    bpy.context.scene.collection.objects.link(skin_only)
    skin_only.parent = arm
    smod = skin_only.modifiers.new("Armature", "ARMATURE")
    smod.object = arm
    skin_only.hide_render = True

    clip_names = [b["clip"] for b in baked]
    report = bake_cloth(arm, shorts, skin_only, clip_names,
                        settle=args.settle, quality=args.quality)
    print("CLOTH", json.dumps(report), flush=True)
    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=args.save_blend)  # pre-cleanup (cloth intact)

    # --- cleanup ---------------------------------------------------------
    bpy.data.objects.remove(collider, do_unlink=True)
    bpy.data.objects.remove(skin_only, do_unlink=True)
    for m in list(shorts.modifiers):
        if m.type == "CLOTH":
            shorts.modifiers.remove(m)
    if shorts.data.shape_keys:
        for kb in shorts.data.shape_keys.key_blocks:
            kb.value = 0.0

    # --- export ----------------------------------------------------------
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.context.scene.objects:
        if o.type in {"ARMATURE", "MESH"}:
            o.select_set(True)
    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_apply=False,
        export_yup=True,
        export_morph=True,
        export_morph_animation=True,
        export_morph_normal=False,
    )
    normalize_glb_times(out_path, skip={"Walk"})
    print("EXPORTED", out_path)
    print("SPEC_RESULT", json.dumps(baked, indent=2))


if __name__ == "__main__":
    main()
