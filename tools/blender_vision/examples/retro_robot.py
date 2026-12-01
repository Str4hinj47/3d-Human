"""Procedural retro tabletop robot built purely in Blender 4.3 Python (`bpy`).

Demonstrates clean coordinate grounding (Z=0), front orientation (-Y), beveled geometry,
multi-material PBR shading (enamel, brushed steel, brass, rubber, emissive), and solid joints.
"""

import math
import bpy


bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color, metallic=0.0, roughness=0.4, coat=0.0, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    if emission and emission_strength > 0:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


mat_teal = make_mat("TealEnamel", (0.11, 0.48, 0.54), metallic=0.15, roughness=0.28, coat=0.6)
mat_cream = make_mat("RetroCream", (0.86, 0.82, 0.72), metallic=0.05, roughness=0.35, coat=0.3)
mat_steel = make_mat("BrushedSteel", (0.62, 0.65, 0.70), metallic=0.88, roughness=0.28)
mat_dark = make_mat("DarkRubber", (0.10, 0.11, 0.13), metallic=0.05, roughness=0.65)
mat_brass = make_mat("VintageBrass", (0.82, 0.62, 0.24), metallic=0.92, roughness=0.22)
mat_visor = make_mat("VisorGlass", (0.04, 0.09, 0.13), metallic=0.1, roughness=0.08, coat=0.9)
mat_cyan = make_mat("CyanGlow", (0.15, 0.92, 1.0), emission=(0.15, 0.92, 1.0), emission_strength=4.5)
mat_red = make_mat("RedBeacon", (0.95, 0.18, 0.14), metallic=0.1, roughness=0.2, emission=(1.0, 0.2, 0.12), emission_strength=2.2)
mat_amber = make_mat("AmberLED", (1.0, 0.68, 0.12), emission=(1.0, 0.65, 0.10), emission_strength=3.0)


def add_box(name, size, loc, mat, bevel=0.03, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    return obj


def add_cyl(name, radius, depth, loc, mat, rot=(0, 0, 0), verts=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    return obj


def add_sphere(name, radius, loc, mat, scale=(1, 1, 1), segs=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=16, radius=radius, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    return obj


# --- Feet & Legs (resting cleanly on Z=0) ---
for side, sx in (("L", -1), ("R", 1)):
    x = sx * 0.21
    # Rubber sole (Z = 0.00 .. 0.03)
    add_box(f"Sole_{side}", (0.22, 0.34, 0.03), (x, -0.04, 0.015), mat_dark, bevel=0.008)
    # Metal boot (Z = 0.03 .. 0.11)
    add_box(f"Foot_{side}", (0.20, 0.30, 0.09), (x, -0.03, 0.07), mat_teal, bevel=0.025)
    # Ankle cuff
    add_cyl(f"Ankle_{side}", 0.085, 0.06, (x, 0.0, 0.12), mat_brass)
    # Lower leg column
    add_cyl(f"Leg_{side}", 0.068, 0.40, (x, 0.0, 0.32), mat_steel)
    # Knee ring
    add_cyl(f"KneeRing_{side}", 0.085, 0.045, (x, 0.0, 0.31), mat_dark)

# --- Pelvis & Waist ---
add_box("Pelvis", (0.58, 0.34, 0.14), (0.0, 0.0, 0.54), mat_cream, bevel=0.035)
add_cyl("WaistPivot", 0.16, 0.09, (0.0, 0.0, 0.63), mat_dark)

# --- Torso ---
add_box("Torso", (0.76, 0.46, 0.68), (0.0, 0.0, 1.00), mat_teal, bevel=0.065)

# Front chest recessed control panel (-Y face)
add_box("ChestFrame", (0.54, 0.06, 0.42), (0.0, -0.22, 1.02), mat_cream, bevel=0.018)
add_box("ChestPanel", (0.46, 0.03, 0.34), (0.0, -0.245, 1.02), mat_dark, bevel=0.008)

# Brass dial gauge on chest left
add_cyl("ChestDialBezel", 0.085, 0.035, (-0.11, -0.255, 1.05), mat_brass, rot=(math.radians(90), 0, 0))
add_cyl("ChestDialFace", 0.068, 0.040, (-0.11, -0.258, 1.05), mat_cream, rot=(math.radians(90), 0, 0))
add_box("ChestDialNeedle", (0.014, 0.018, 0.058), (-0.095, -0.285, 1.068), mat_red, bevel=0.002, rot=(0, math.radians(-35), 0))

# Chest status LEDs on chest right
add_sphere("ChestLED_1", 0.022, (0.06, -0.262, 1.11), mat_cyan)
add_sphere("ChestLED_2", 0.022, (0.13, -0.262, 1.11), mat_amber)
add_sphere("ChestLED_3", 0.022, (0.20, -0.262, 1.11), mat_red)

# Horizontal speaker grille bars
for i in range(3):
    add_box(f"ChestVent_{i}", (0.18, 0.022, 0.018), (0.12, -0.260, 0.99 - i * 0.045), mat_steel, bevel=0.004)

# Backpack power unit on +Y rear
add_box("Backpack", (0.48, 0.16, 0.46), (0.0, 0.27, 1.02), mat_cream, bevel=0.035)
add_cyl("PowerCell_L", 0.065, 0.32, (-0.12, 0.34, 1.02), mat_brass)
add_cyl("PowerCell_R", 0.065, 0.32, (0.12, 0.34, 1.02), mat_brass)

# --- Neck & Head ---
add_cyl("Neck", 0.11, 0.14, (0.0, 0.0, 1.38), mat_steel)
add_cyl("NeckCollar", 0.15, 0.045, (0.0, 0.0, 1.35), mat_brass)

add_box("Head", (0.62, 0.46, 0.48), (0.0, 0.0, 1.68), mat_teal, bevel=0.06)
add_box("FaceBezel", (0.50, 0.05, 0.34), (0.0, -0.215, 1.68), mat_cream, bevel=0.02)
add_box("VisorScreen", (0.44, 0.03, 0.28), (0.0, -0.236, 1.68), mat_visor, bevel=0.01)

# Friendly glowing eyes & mouth bar
add_sphere("Eye_L", 0.048, (-0.11, -0.252, 1.72), mat_cyan, scale=(1.0, 0.45, 1.15))
add_sphere("Eye_R", 0.048, (0.11, -0.252, 1.72), mat_cyan, scale=(1.0, 0.45, 1.15))
add_box("MouthBar", (0.16, 0.018, 0.024), (0.0, -0.254, 1.60), mat_cyan, bevel=0.006)

# Side ear dishes
for side, sx in (("L", -1), ("R", 1)):
    add_cyl(f"EarBase_{side}", 0.09, 0.06, (sx * 0.32, 0.0, 1.68), mat_brass, rot=(0, math.radians(90), 0))
    add_sphere(f"EarCap_{side}", 0.055, (sx * 0.36, 0.0, 1.68), mat_cream, scale=(0.55, 1.0, 1.0))

# Top antenna
add_cyl("AntennaBase", 0.065, 0.045, (0.0, 0.0, 1.93), mat_brass)
add_cyl("AntennaMast", 0.018, 0.28, (0.0, 0.0, 2.08), mat_steel)
add_sphere("AntennaTip", 0.052, (0.0, 0.0, 2.24), mat_red)

# --- Articulated Arms ---
for side, sx in (("L", -1), ("R", 1)):
    # Shoulder joint
    add_sphere(f"Shoulder_{side}", 0.10, (sx * 0.44, 0.0, 1.18), mat_brass)
    # Upper arm slightly angled outward
    add_cyl(f"UpperArm_{side}", 0.058, 0.30, (sx * 0.51, 0.0, 1.02), mat_steel, rot=(0, math.radians(-sx * 16), 0))
    # Elbow sphere
    add_sphere(f"Elbow_{side}", 0.072, (sx * 0.55, 0.0, 0.87), mat_dark)
    # Forearm angled slightly forward (-Y)
    add_cyl(f"Forearm_{side}", 0.054, 0.28, (sx * 0.55, -0.07, 0.74), mat_cream, rot=(math.radians(26), 0, 0))
    # Wrist collar
    add_cyl(f"Wrist_{side}", 0.058, 0.035, (sx * 0.55, -0.135, 0.61), mat_brass, rot=(math.radians(26), 0, 0))
    # Cute pincer claw (palm + two fingers)
    add_box(f"Palm_{side}", (0.085, 0.075, 0.05), (sx * 0.55, -0.155, 0.57), mat_dark, bevel=0.01)
    add_box(f"FingerOuter_{side}", (0.024, 0.035, 0.085), (sx * 0.585, -0.17, 0.51), mat_steel, bevel=0.005, rot=(0, math.radians(sx * 12), 0))
    add_box(f"FingerInner_{side}", (0.024, 0.035, 0.085), (sx * 0.515, -0.17, 0.51), mat_steel, bevel=0.005, rot=(0, math.radians(-sx * 12), 0))
