"""Apply a named test pose to the rigged master blend and save a posed copy.
Usage (inside Blender): blender --background --python pose_test.py -- <pose_name>
Local bone axes (by construction): X = flexion/sideways hinge, Y = along bone (twist), Z = abduction.
Signs below are first-guess; fix after visual inspection.
"""
import bpy
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "output/EvilKing_Rigged_Master.blend")
OUTDIR = os.path.join(HERE, "renders")

# bone -> (rx, ry, rz) degrees, optional loc (x,y,z) metres in bone-local space
POSES = {
    "stride": {
        "rot": {
            "pelvis": (0, 6, 4),
            "spine": (2, -8, 0),
            "chest": (3, 10, 0),
            "head": (0, -6, 0),
            "thigh.L": (48, 0, 3), "shin.L": (-14, 0, 0), "foot.L": (8, 0, 0), "toe.L": (6, 0, 0),
            "thigh.R": (-38, 0, -3), "shin.R": (-30, 0, 0), "foot.R": (-14, 0, 0), "toe.R": (-18, 0, 0),
            "upperarm.L": (-35, 0, 6), "forearm.L": (38, 0, 0), "hand.L": (8, 0, 0),
            "upperarm.R": (30, 0, -6), "forearm.R": (52, 0, 0), "hand.R": (8, 0, 0),
        },
        "loc": {"pelvis": (0, -0.03, 0)},
    },
    "raise": {
        "rot": {
            "neck": (0, 18, 0),
            "head": (8, 28, 0),
            "clavicle.L": (0, 0, 12), "upperarm.L": (0, 0, 98), "forearm.L": (28, 0, 0), "hand.L": (12, 0, 0),
            "clavicle.R": (0, 0, -12), "upperarm.R": (0, 0, -98), "forearm.R": (28, 0, 0), "hand.R": (12, 0, 0),
            "spine": (0, 4, 0), "chest": (0, 6, 0),
        },
        "loc": {},
    },
    "crouch": {
        "rot": {
            "pelvis": (16, -10, 0),
            "spine": (20, -6, 0),
            "chest": (12, -16, 0),
            "neck": (-10, 10, 0),
            "head": (-6, 20, 0),
            "thigh.L": (55, 0, 4), "shin.L": (-68, 0, 0), "foot.L": (18, 0, 0),
            "thigh.R": (45, 0, -4), "shin.R": (-58, 0, 0), "foot.R": (16, 0, 0),
            "clavicle.L": (0, 0, 8), "upperarm.L": (32, 0, 34), "forearm.L": (55, 0, 0),
            "clavicle.R": (0, 0, -8), "upperarm.R": (72, 0, -42), "forearm.R": (42, 0, 0),
        },
        "loc": {"pelvis": (0, -0.30, 0)},
    },
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    name = argv[0] if argv else "stride"
    assert name in POSES, name
    src = argv[1] if len(argv) > 1 else SRC
    bpy.ops.wm.open_mainfile(filepath=src)
    arm = bpy.data.objects["EvilKing_Armature"]
    pose = POSES[name]
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    for bone, (rx, ry, rz) in pose["rot"].items():
        arm.pose.bones[bone].rotation_euler = (
            math.radians(rx), math.radians(ry), math.radians(rz))
    for bone, loc in pose["loc"].items():
        arm.pose.bones[bone].location = loc
    out = os.path.join(OUTDIR, f"pose_{name}.blend")
    os.makedirs(OUTDIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print("[pose saved]", out)


if __name__ == "__main__":
    main()
