"""Finger layout for the Evil Guard gauntlet, measured from the mesh.

Each digit: a lateral band in y (both hands share the y layout, only x mirrors)
and a 3-point joint chain in character-left coordinates (|x|):
MCP (knuckle) -> PIP (middle plate) -> TIP.

Measured by taking, per y-window, the mean position of the verts at the top of the
finger block (z ~ 0.927) and at its lowest reachable z, on the rest mesh.
"""

DIGITS = [
    # name      y band            MCP                     PIP                     TIP
    ("thumb",  (-0.1585, -0.1340), (0.478, -0.1455, 0.9305), (0.508, -0.1445, 0.9015), (0.5185, -0.1420, 0.8755)),
    ("index",  (-0.1340, -0.1160), (0.5210, -0.1240, 0.9300), (0.5230, -0.1245, 0.9005), (0.5260, -0.1255, 0.8655)),
    ("middle", (-0.1160, -0.0980), (0.5270, -0.1060, 0.9310), (0.5285, -0.1060, 0.9005), (0.5300, -0.1065, 0.8645)),
    ("ring",   (-0.0980, -0.0790), (0.5340, -0.0895, 0.9310), (0.5325, -0.0905, 0.9005), (0.5310, -0.0915, 0.8670)),
    ("pinky",  (-0.0790, -0.0495), (0.5375, -0.0660, 0.9300), (0.5360, -0.0675, 0.9050), (0.5345, -0.0685, 0.8795)),
]

# knuckle height above which a vert is palm, not finger
FINGER_TOP = 0.9325
FINGER_INNER_X = 0.4420          # |x| below this is wrist / palm edge


def finger_bones():
    """Yield (bone_name, spec) for both hands, ready to merge into guard_rig.BONES."""
    out = []
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        for nm, (y0, y1), mcp, pip, tip in DIGITS:
            b1, b2 = f"{nm}_01.{side}", f"{nm}_02.{side}"
            out.append((b1, dict(head=(mcp[0]*sgn, mcp[1], mcp[2]),
                                 tail=(pip[0]*sgn, pip[1], pip[2]),
                                 parent=f"hand.{side}", connect=False, deform=True,
                                 roll=(-sgn, 0, 0))))
            out.append((b2, dict(head=(pip[0]*sgn, pip[1], pip[2]),
                                 tail=(tip[0]*sgn, tip[1], tip[2]),
                                 parent=b1, connect=True, deform=True,
                                 roll=(-sgn, 0, 0))))
    return out


def curl(amount, side_scale=None):
    """Return {finger bone: (rx, ry, rz)} in degrees. rx<0 curls the tips forward (-Y).
    amount is the PIP flex in degrees; the distal joint follows at 0.8x, thumb at 0.55x."""
    d = {}
    for nm, (y0, y1), mcp, pip, tip in DIGITS:
        k = 0.55 if nm == "thumb" else (0.7 if nm == "pinky" else 1.0)
        for side in ("L", "R"):
            s = 1.0 if side_scale is None else side_scale.get(side, 1.0)
            d[f"{nm}_01.{side}"] = (-amount * k * s, 0.0, 0.0)
            d[f"{nm}_02.{side}"] = (-amount * 0.8 * k * s, 0.0, 0.0)
    return d
