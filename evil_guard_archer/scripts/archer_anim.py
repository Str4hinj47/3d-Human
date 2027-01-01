"""
Test animations for the rigged Evil Kings Guard ARCHER + game-ready GLB export.

Same four clips, same 24 fps, same foot-planting solver as the first guard, so the two
characters can share an animation set in-engine: Idle 60, Walk 48, Wave 60, Slash 48.

Bone axes used below (the model faces -Y, +X is the character's LEFT):
  rx > 0  tips a downward limb BACKWARD (+Y)   -> knee flexion is rx > 0
  ry > 0  tips a downward limb toward -X        -> outward for the RIGHT arm
Foot contact is solved analytically: each frame the sampled skin vertices of the
support foot are skinned with the same linear blend as Blender, and the pelvis is
dropped until that foot rests on Z = 0, so the guard never floats.
"""
import bpy, math, json, sys, os
from mathutils import Matrix, Vector
from archer_digit_table import curl
from math import pi, sin, cos, exp
import numpy as np

BLEND = "/home/user/work/archer_rigged.blend"
OUT   = "/home/user/work/export/archer"
FPS   = 24


# ------------------------------------------------------------------ small maths
def pwrap(a):
    while a > pi:  a -= 2 * pi
    while a < -pi: a += 2 * pi
    return a


def bump(phase, centre, width):
    return exp(-((pwrap(phase - centre)) / width) ** 2)


def ease(a, b, x):
    t = max(0.0, min(1.0, (x - a) / max(b - a, 1e-6)))
    return t * t * (3 - 2 * t)


def rot_mat(rx, ry, rz):
    m = Matrix.Identity(4)
    for ang, ax in ((rz, 2), (ry, 1), (rx, 0)):
        if ang:
            m = Matrix.Rotation(math.radians(ang), 4, "XYZ"[ax]) @ m
    return m


def fcurves_of(act):
    direct = getattr(act, "fcurves", None)
    if direct is not None:
        return list(direct)
    out = []
    for layer in getattr(act, "layers", []):
        for slot in getattr(layer, "slots", []):
            out.extend(list(getattr(slot, "fcurves", [])))
    return out


# ------------------------------------------------------------------ rig driving
class RigDriver:
    def __init__(self, rig):
        self.rig = rig
        # clearing animation_data does NOT reset pose.bones: whatever the previous
        # bake left in the pose would be captured as 'rest' and inherited by every
        # clip, so force the skeleton back to its bind pose first.
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        self.names = [b.name for b in rig.data.bones]
        self.rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
        order, seen = [], set()
        def visit(n):
            if n in seen:
                return
            if self.parent[n]:
                visit(self.parent[n])
            seen.add(n)
            order.append(n)
        for n in self.names:
            visit(n)
        self.order = order
        self.rel = {n: ((self.rest[self.parent[n]].inverted() @ self.rest[n])
                        if self.parent[n] else self.rest[n]) for n in self.names}
        self.arm = {}

    def apply(self, params, root_dz=0.0):
        """params[bone] = (rx, ry, rz[, (dx,dy,dz)]); root_dz shifts the whole body.

        The vertical offset is applied to the root bone ONLY: connected bones
        cannot carry a translation, so pushing it down the chain would be clamped.
        """
        self.arm = {}
        for name in self.order:
            p = self.parent[name]
            if p is None:                                   # root of the hierarchy
                base = self.rel[name].copy()
                if root_dz:
                    base.translation.z += root_dz
                self.arm[name] = base
                continue
            chain = self.arm[p] @ self.rel[name]
            v = params.get(name)
            if v is not None:
                rx = v[0] if len(v) > 0 else 0.0
                ry = v[1] if len(v) > 1 else 0.0
                rz = v[2] if len(v) > 2 else 0.0
                loc = Vector(v[3]) if len(v) > 3 else Vector((0, 0, 0))
                head = chain.translation
                m = (Matrix.Translation(head) @ rot_mat(rx, ry, rz)
                     @ Matrix.Translation(-head) @ chain)
                m.translation = chain.translation + loc
                self.arm[name] = m
            else:
                self.arm[name] = chain
        for n in self.order:
            self.rig.pose.bones[n].matrix = self.arm[n]
            # Blender resolves each pose assignment against the parent's *current*
            # state; without an update between bones the chain drifts up to 18 cm /
            # 27 deg away from the intended pose.
            bpy.context.view_layer.update()
        return self


class FootGrounding:
    """
    Exact LBS foot height, sampled from the real skin weights.

    'legs'  = every vertex dominated by a leg bone (whole soles + heels, not just
              the ones weighted 100% to the foot bone), so the value the solver
              uses is the point the renderer will actually show.
    """
    LEGS = {"L": ("thigh.L", "shin.L", "foot.L", "toe.L"),
            "R": ("thigh.R", "shin.R", "foot.R", "toe.R")}
    FEET = {"L": ("foot.L", "toe.L"), "R": ("foot.R", "toe.R")}

    def __init__(self, mesh, rig):
        me = mesh.data
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        V = co.reshape(-1, 3)
        self.names = [b.name for b in rig.data.bones]
        j = {n: i for i, n in enumerate(self.names)}
        W = np.zeros((len(me.vertices), len(self.names)))
        for v in me.vertices:
            for g in v.groups:
                idx = j.get(mesh.vertex_groups[g.group].name)
                if idx is not None:
                    W[v.index, idx] = g.weight
        self.bind = {n: rig.data.bones[n].matrix_local.inverted() for n in self.names}
        legcols = [j[b] for side in self.LEGS for b in self.LEGS[side]]
        legs = W[:, legcols].max(axis=1) >= 0.5
        self.sets = {}
        for side in ("L", "R"):
            foot = W[:, [j[b] for b in self.FEET[side]]].sum(axis=1) >= 0.5
            self.sets[f"foot{side}"] = (V[foot].copy(), W[foot].copy())
        self.sets["legs"] = (V[legs].copy(), W[legs].copy())
        print(f"  grounding sets: legs={len(self.sets['legs'][0])} "
              f"footL={len(self.sets['footL'][0])} footR={len(self.sets['footR'][0])} verts")

    def min_z(self, arm, which="legs"):
        V, W = self.sets[which]
        P = np.zeros_like(V)
        for i, n in enumerate(self.names):
            w = W[:, i]
            nz = np.flatnonzero(w > 1e-4)
            if not len(nz):
                continue
            M = np.array(arm[n]) @ np.array(self.bind[n])
            P[nz] += w[nz, None] * (V[nz] @ M[:3, :3].T + M[:3, 3])
        return float(P[:, 2].min())


# ------------------------------------------------------------------ clip library
def fingers_for(clip, f, T):
    """Per-clip digit flex in degrees (0 = straight, 45 = firm grip)."""
    if clip == "Idle":
        return curl(6 + 3 * sin(2 * pi * f / T))
    if clip == "Walk":
        return curl(13)
    if clip == "Wave":
        return curl(3)
    if clip == "Slash":
        wind = ease(2, 12, f) * (1 - ease(15, 18, f))
        hit = ease(14, 17, f) * (1 - ease(30, 44, f))
        return curl(20 + 42 * hit - 10 * wind)
    return {}


def clip_idle(f, T=60):
    ph = 2 * pi * f / T
    br = 0.5 - 0.5 * cos(ph)
    look = sin(ph * 0.5)
    return {}, {
        "hips":     (1.0 * br, 1.5 * sin(ph * 0.5), 0.0),
        "spine_01": (1.0 * br, 0.0, 0.0),
        "spine_02": (2.2 * br, 1.0 * sin(ph * 0.5), 0.0),
        "spine_03": (1.4 * br, 0.0, 0.0),
        "neck":     (-1.2 * br, 0.0, 0.0),
        "head":     (-1.4 * br, 5.0 * look, 0.0),
        "plume":    (-3.0 * sin(ph), 0.0, 2.0 * sin(ph * 0.5)),
        "shoulder.L": (-1.5 * br, 0.0, 1.2 * br),
        "shoulder.R": (-1.5 * br, 0.0, -1.2 * br),
        "upper_arm.L": (-2.0 * br, 0.0, 2.2 + 1.5 * br),
        "upper_arm.R": (-2.0 * br, 0.0, -2.2 - 1.5 * br),
        "forearm.L": (-8.0 - 4.0 * br, 0.0, 0.0),
        "forearm.R": (-8.0 - 4.0 * br, 0.0, 0.0),
        "hand.L":   (0.0, 3.0 * sin(ph * 0.5), 0.0),
        "hand.R":   (0.0, -3.0 * sin(ph * 0.5), 0.0),
    }


def clip_walk(f, T=48):
    ph = 2 * pi * (f - 1) / T
    L, R = ph, ph + pi

    def leg(p):
        thigh = -15.0 * cos(p)
        knee = 11 + 13 * bump(p, 0.7, 0.9) + 42 * bump(p, 4.35, 0.72)
        foot = 15 * bump(p, pi - 0.2, 0.5) - 11 * bump(p, 4.7, 0.6)
        return thigh, knee, foot

    tl, kl, fl = leg(L)
    tr, kr, fr = leg(R)
    stance = "L" if pwrap(ph) >= 0 else "R"          # planted foot this half cycle
    params = {
        "hips":     (1.5, 4.0 * sin(ph), 2.0 * sin(ph)),
        "spine_01": (-0.5, -2.0 * sin(ph), 0.0),
        "spine_02": (-2.5 - 0.8 * cos(2 * ph), -3.0 * sin(ph), 0.0),
        "spine_03": (-1.5, -1.5 * sin(ph), 0.0),
        "neck":     (2.0, 1.2 * sin(ph), 0.0),
        "head":     (1.0, -1.8 * sin(ph), 0.0),
        "plume":    (-5.0 * sin(2 * ph), 3.0 * sin(ph), 0.0),
        "thigh.L":  (tl, 0, 1.0), "shin.L": (kl, 0, 0), "foot.L": (fl, 0, 0),
        "thigh.R":  (tr, 0, -1.0), "shin.R": (kr, 0, 0), "foot.R": (fr, 0, 0),
        "upper_arm.L": (14 * cos(ph) - 3, 0, 6.5),
        "upper_arm.R": (14 * cos(ph + pi) - 3, 0, -6.5),
        "forearm.L": (-13 - 11 * max(0.0, -cos(ph)), 0, 0),
        "forearm.R": (-13 - 11 * max(0.0, cos(ph)), 0, 0),
        "hand.L":  (-2 * cos(ph), 0, 0),
        "hand.R":  (2 * cos(ph), 0, 0),
        "shoulder.L": (0, 0, 1.5), "shoulder.R": (0, 0, -1.5),
    }
    return stance, params


def clip_wave(f, T=60):
    up = ease(4, 15, f) * (1 - ease(48, 58, f))
    wav = sin(2 * pi * (f - 16) / 9.0) * (1 if 16 <= f <= 48 else 0)
    return None, {
        "hips":     (0.5 * up, 2.5 * up, -1.5 * up),
        "spine_01": (0.5 * up, 1.5 * up, 0.0),
        "spine_02": (1.2 * up, 3.0 * up, -1.2 * up),
        "spine_03": (0.8 * up, 1.5 * up, 0.0),
        "neck":     (-1.5 * up, 2.0 * up, 0.0),
        "head":     (-2.0 * up, 7.0 * up, 0.0),
        "plume":    (-4 * up, 4 * wav * up, 0),
        "shoulder.R": (-5 * up, 0, -7 * up),
        "upper_arm.R": (-22 * up, 66 * up, 0.0),
        "forearm.R":   (-78 * up - 10 * wav * up, 0, 0),
        "hand.R":      (0, 30 * wav * up, 0),
        "shoulder.L":  (0, 0, 1.0),
        "upper_arm.L": (0, 0, 2.0),
        "forearm.L":   (-8, 0, 0),
    }


def clip_slash(f, T=48):
    wind = ease(2, 12, f) * (1 - ease(15, 18, f))      # coil & raise
    hit = ease(14, 17, f) * (1 - ease(30, 44, f))      # strike & follow-through
    hold = 1 - ease(17, 24, f)
    c = wind + hit
    return None, {
        "hips":     (2.0 * hit - 1.5 * wind, -15 * wind + 18 * hit, 0.0),
        "spine_01": (-3 * wind + 4 * hit, -7 * wind + 9 * hit, 0.0),
        "spine_02": (-5 * wind + 7 * hit, -8 * wind + 11 * hit, 0.0),
        "spine_03": (-4 * wind + 5 * hit, -5 * wind + 7 * hit, 0.0),
        "neck":     (2 * wind - 3 * hit, 3 * wind - 3 * hit, 0.0),
        "head":     (5 * wind - 9 * hit, 7 * wind - 9 * hit, 0.0),
        "plume":    (9 * wind - 12 * hit, 0, 0),
        "shoulder.R": (-5 * wind - 8 * hit, 0, -8 * wind),
        "upper_arm.R": (58 * wind - 120 * hit, 24 * wind - 34 * hit, 0.0),
        "forearm.R":   (-40 * wind - 12 * hit, 0, 0),
        "hand.R":      (-4 * wind - 14 * hit, 0, 0),
        "shoulder.L":  (3 * hit, 0, 4 * wind),
        "upper_arm.L": (-14 * wind - 22 * hit, 0, 7 * wind + 5 * hit),
        "forearm.L":   (-30 * wind - 25 * hit, 0, 0),
        "hand.L":      (-6 * hit, 0, 0),
        "thigh.L":     (4 * wind - 7 * hit, 0, 0),
        "shin.L":      (10 * wind + 12 * hit, 0, 0),
        "foot.L":      (-3 * wind - 6 * hit, 0, 0),
        "thigh.R":     (-2 * wind + 5 * hit, 0, 0),
        "shin.R":      (8 * wind + 14 * hit, 0, 0),
        "foot.R":      (10 * wind + 8 * hit, 0, 0),
    }


CLIPS = [("Idle", 60, clip_idle), ("Walk", 48, clip_walk),
         ("Wave", 60, clip_wave), ("Slash", 48, clip_slash)]


# ------------------------------------------------------------------ main
def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    rig, mesh = bpy.data.objects["Archer_Rig"], bpy.data.objects["Archer"]
    rig.animation_data_clear()
    rig.animation_data_create()
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    d = RigDriver(rig)
    ground = FootGrounding(mesh, rig)
    sc = bpy.context.scene
    sc.render.fps = FPS
    os.makedirs(OUT, exist_ok=True)

    only = os.environ.get("ONLY_CLIP")
    clips = [c for c in CLIPS if not only or c[0] == only]
    summary, grounding_log = [], {}
    for name, T, fn in clips:
        act = bpy.data.actions.new(name)
        rig.animation_data.action = act
        float_log = []
        # measured offsets from the previously exported GLB (viewer-exact), if any
        table = []
        tpath = f"{OUT}/root_offset_{name.lower()}.json"
        if os.path.exists(tpath):
            table = json.load(open(tpath))
        for f in range(1, T + 1):
            stance, params = fn(f, T)
            params = dict(params, **fingers_for(name, f, T))
            if table:
                d.apply(params, root_dz=table[f - 1] + float(os.environ.get("TEST_SHIFT", "0")))
                z = -table[f - 1]
            else:
                d.apply(params)
                z = ground.min_z(d.arm, "legs")
                d.apply(params, root_dz=-z)                   # rest the lowest foot on Z=0
            float_log.append({"frame": f, "pre": round(z, 4),
                              "residual_mm": round(ground.min_z(d.arm, "legs") * 1000, 2),
                              "footL_cm": round(ground.min_z(d.arm, "footL") * 100, 1),
                              "footR_cm": round(ground.min_z(d.arm, "footR") * 100, 1)})
            for bname in d.names:
                pb = rig.pose.bones[bname]
                pb.keyframe_insert("rotation_quaternion", frame=f)
                pb.keyframe_insert("location", frame=f)
        for fc in fcurves_of(act):
            for kp in getattr(fc, "keyframe_points", []):
                try:
                    kp.interpolation = "BEZIER"
                except (AttributeError, RuntimeError):
                    pass
        try:
            act.frame_range = (1, T)
        except (AttributeError, RuntimeError):
            pass
        tr = rig.animation_data.nla_tracks.new()
        tr.name = name
        strip = tr.strips.new(act.name, 1, act)
        strip.name = name
        strip.frame_start, strip.frame_end = 1, T
        strip.action.name = name
        strip.action.use_fake_user = True
        rig.animation_data.action = None
        worst = max(abs(e["pre"]) for e in float_log)
        resid = max(abs(e["residual_mm"]) for e in float_log)
        # validate the analytic skinning against Blender's real armature modifier
        stance, params = fn(max(1, T // 2), T)
        params = dict(params, **fingers_for(name, max(1, T // 2), T))
        d.apply(params)
        z_pred = ground.min_z(d.arm, "legs")
        d.apply(params, root_dz=-z_pred)
        tracks = list(rig.animation_data.nla_tracks)
        for tr in tracks:                       # otherwise the baked pose overrides this one
            tr.mute = True
        bpy.context.view_layer.update()
        ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mw = np.array(ev.matrix_world)
        co = np.empty(len(ev.data.vertices) * 3)
        ev.data.vertices.foreach_get("co", co)
        ez = float((co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3])[:, 2].min())
        for tr in tracks:
            tr.mute = False
        bpy.context.view_layer.update()
        grounding_log[name] = {"max_correction_m": round(worst, 4),
                               "max_residual_mm": round(resid, 2),
                               "skin_check": {"predicted_cm": round(z_pred * 100, 2),
                                              "blender_min_z_after_shift_cm": round(ez * 100, 2)},
                               "per_frame": float_log}
        summary.append({"clip": name, "frames": T, "fps": FPS,
                        "seconds": round(T / FPS, 2), "keyed_bones": len(d.names),
                        "foot_planting": {k: v for k, v in grounding_log[name].items()
                                          if k != "per_frame"}})
        print(f"clip {name:6s} {T} frames ({T/FPS:.2f}s) | correction up to {worst*100:.1f} cm | "
              f"residual {resid:.2f} mm | skin check pred {z_pred*100:+.2f} cm vs blender {ez*100:+.2f} cm")

    sc.frame_start, sc.frame_end = 1, max(t for _, t, _ in clips)
    if not only:
        # four live NLA tracks would superimpose into one blended pose, so keep a
        # single clip active; the others stay available with one click.
        tracks = list(rig.animation_data.nla_tracks)
        for i, tr in enumerate(tracks):
            for st in tr.strips:
                st.extrapolation = "HOLD"
                st.mute = False
            tr.mute = (i != 0)
        sc.frame_set(1)
        bpy.context.view_layer.update()
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        print("blend:", BLEND, "| active track:", tracks[0].name,
              "| muted:", [t.name for t in tracks[1:]])

    glb = f"{OUT}/archer_{only.lower() if only else 'all'}.glb"
    valid = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    want = dict(export_format="GLB", export_yup=True, export_animations=True,
                export_skins=True, export_materials="EXPORT", export_apply=False,
                export_morph=False, export_extras=False, export_image_format="AUTO",
                export_def_bones=False, export_rest_position_armature=True)
    kw = {k: v for k, v in want.items() if k in valid}
    bpy.ops.export_scene.gltf(filepath=glb, **kw)
    print("glb:", glb, f"{os.path.getsize(glb)/1e6:.1f} MB")

    import struct
    raw = open(glb, "rb").read()
    gj = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])
    print("glTF animations:", [a["name"] for a in gj.get("animations", [])])
    print("glTF joints:", len(gj["skins"][0]["joints"]), "| textures:", len(gj.get("textures", [])))
    with open(f"{OUT}/animation_summary.json", "w") as fh:
        json.dump(summary, fh, indent=1)
    with open(f"{OUT}/grounding_log.json", "w") as fh:
        json.dump(grounding_log, fh)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    sys.argv = sys.argv[:1]
    main()
