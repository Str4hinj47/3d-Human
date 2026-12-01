"""Precision 3D Architectural BMesh Builder & PBR Material Library for Blender 4.x.

Provides watertight manifold architectural primitives:
- Thick masonry walls with exact rectangular window/door reveals & continuous metric UVs
- Extruded 2D architectural moldings (cornices, sloped sills, coping caps, corbels, awnings)
- Oriented beveled boxes with metric triplanar or face-fitted UVs
- Arbitrary 3D point-to-point cylinders, conduits, tie-rods, handrails & multi-bend pipe runs
- Calibrated Principled BSDF materials wired to Albedo + Normal + Roughness maps (Cycles + glTF ready)
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable, Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector


def set_principled_socket(bsdf: bpy.types.Node, names: Sequence[str], value) -> None:
    """Safely set a Principled BSDF socket across Blender 4.x socket naming conventions."""
    for n in names:
        if n in bsdf.inputs:
            bsdf.inputs[n].default_value = value
            return


class ArchMaterialLibrary:
    """Builds physically calibrated PBR materials backed by generated textures & Principled BSDF."""

    def __init__(self, tex_dir: Path):
        self.tex_dir = Path(tex_dir).resolve()
        self.cache: dict[str, bpy.types.Material] = {}
        self._img_cache: dict[str, bpy.types.Image] = {}

    def _load_img(self, filename: str, non_color: bool = False) -> bpy.types.Image:
        key = f"{filename}:{non_color}"
        if key in self._img_cache:
            return self._img_cache[key]
        p = self.tex_dir / filename
        img = bpy.data.images.load(str(p), check_existing=True)
        if non_color:
            img.colorspace_settings.name = "Non-Color"
        else:
            img.colorspace_settings.name = "sRGB"
        try:
            img.pack()
        except Exception:
            pass
        self._img_cache[key] = img
        return img

    def textured_pbr(
        self,
        name: str,
        albedo_file: str,
        normal_file: str | None = None,
        roughness_file: str | None = None,
        normal_strength: float = 1.0,
        metallic: float = 0.0,
        roughness_val: float = 0.75,
        tint: tuple[float, float, float, float] | None = None,
        emission_strength: float = 0.0,
    ) -> bpy.types.Material:
        if name in self.cache:
            return self.cache[name]

        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes = nt.nodes
        links = nt.links
        nodes.clear()

        out = nodes.new("ShaderNodeOutputMaterial")
        out.location = (520, 0)
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (200, 0)
        links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        set_principled_socket(bsdf, ["Metallic"], metallic)
        set_principled_socket(bsdf, ["Roughness"], roughness_val)

        tex_alb = nodes.new("ShaderNodeTexImage")
        tex_alb.location = (-360, 220)
        tex_alb.image = self._load_img(albedo_file, non_color=False)

        if tint is not None:
            mix = nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.location = (-80, 220)
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = tint
            links.new(tex_alb.outputs["Color"], mix.inputs[6])
            links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

        if emission_strength > 0.0:
            links.new(tex_alb.outputs["Color"], bsdf.inputs["Emission Color"])
            set_principled_socket(bsdf, ["Emission Strength"], emission_strength)

        if roughness_file:
            tex_rgh = nodes.new("ShaderNodeTexImage")
            tex_rgh.location = (-360, -40)
            tex_rgh.image = self._load_img(roughness_file, non_color=True)
            links.new(tex_rgh.outputs["Color"], bsdf.inputs["Roughness"])

        if normal_file:
            tex_nrm = nodes.new("ShaderNodeTexImage")
            tex_nrm.location = (-420, -320)
            tex_nrm.image = self._load_img(normal_file, non_color=True)
            nmap = nodes.new("ShaderNodeNormalMap")
            nmap.location = (-100, -300)
            nmap.inputs["Strength"].default_value = normal_strength
            links.new(tex_nrm.outputs["Color"], nmap.inputs["Color"])
            links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        self.cache[name] = mat
        return mat

    def solid_pbr(
        self,
        name: str,
        color: tuple[float, float, float],
        roughness: float = 0.45,
        metallic: float = 0.0,
        ior: float = 1.48,
        transmission: float = 0.0,
        alpha: float = 1.0,
        emission_color: tuple[float, float, float] | None = None,
        emission_strength: float = 0.0,
        bump_noise_scale: float = 0.0,
        bump_strength: float = 0.05,
    ) -> bpy.types.Material:
        if name in self.cache:
            return self.cache[name]

        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes = nt.nodes
        links = nt.links
        nodes.clear()

        out = nodes.new("ShaderNodeOutputMaterial")
        out.location = (460, 0)
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (160, 0)
        links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        set_principled_socket(bsdf, ["Base Color"], (color[0], color[1], color[2], 1.0))
        set_principled_socket(bsdf, ["Roughness"], roughness)
        set_principled_socket(bsdf, ["Metallic"], metallic)
        set_principled_socket(bsdf, ["IOR"], ior)
        if transmission > 0.0:
            set_principled_socket(bsdf, ["Transmission Weight", "Transmission"], transmission)
        if alpha < 1.0:
            set_principled_socket(bsdf, ["Alpha"], alpha)
            if hasattr(mat, "blend_method"):
                mat.blend_method = "BLEND"
        if emission_color and emission_strength > 0.0:
            set_principled_socket(
                bsdf,
                ["Emission Color", "Emission"],
                (emission_color[0], emission_color[1], emission_color[2], 1.0),
            )
            set_principled_socket(bsdf, ["Emission Strength"], emission_strength)

        if bump_noise_scale > 0.0:
            tex_coord = nodes.new("ShaderNodeTexCoord")
            tex_coord.location = (-520, -240)
            noise = nodes.new("ShaderNodeTexNoise")
            noise.location = (-320, -240)
            noise.inputs["Scale"].default_value = bump_noise_scale
            noise.inputs["Detail"].default_value = 6.0
            noise.inputs["Roughness"].default_value = 0.65
            bump = nodes.new("ShaderNodeBump")
            bump.location = (-90, -240)
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.008
            links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
            links.new(noise.outputs["Fac"], bump.inputs["Height"])
            links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        self.cache[name] = mat
        return mat

    def make_arch_glass(
        self,
        name: str,
        tint: tuple[float, float, float] = (0.72, 0.84, 0.88),
        roughness: float = 0.03,
        alpha: float = 0.22,
        ior: float = 1.52,
    ) -> bpy.types.Material:
        """Noise-free Cycles & glTF-compatible architectural glazing shader."""
        if name in self.cache:
            return self.cache[name]

        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes = nt.nodes
        links = nt.links
        nodes.clear()

        out = nodes.new("ShaderNodeOutputMaterial")
        out.location = (460, 0)
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (160, 0)
        links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        set_principled_socket(bsdf, ["Base Color"], (tint[0], tint[1], tint[2], 1.0))
        set_principled_socket(bsdf, ["Roughness"], roughness)
        set_principled_socket(bsdf, ["Metallic"], 0.0)
        set_principled_socket(bsdf, ["IOR"], ior)
        set_principled_socket(bsdf, ["Specular IOR Level", "Specular"], 0.85)
        set_principled_socket(bsdf, ["Coat Weight", "Clearcoat"], 1.0)
        set_principled_socket(bsdf, ["Coat Roughness", "Clearcoat Roughness"], roughness)
        set_principled_socket(bsdf, ["Alpha"], alpha)
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"

        self.cache[name] = mat
        return mat


class SubsystemMesh:
    """Accumulates watertight architectural geometry into a single multi-material Blender Mesh Object."""

    def __init__(self, name: str):
        self.name = name
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.materials: list[bpy.types.Material] = []
        self._mat_map: dict[str, int] = {}

    def mat_slot(self, mat: bpy.types.Material) -> int:
        if mat.name not in self._mat_map:
            self._mat_map[mat.name] = len(self.materials)
            self.materials.append(mat)
        return self._mat_map[mat.name]

    def _assign_triplanar_uv(self, faces: Iterable[bmesh.types.BMFace], uv_scale: float) -> None:
        inv = 1.0 / max(uv_scale, 1e-5)
        uv_layer = self.uv_layer
        for f in faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                # Keep Z as vertical V coordinate on all vertical/sloped walls so courses align!
                if az > 0.82:
                    u, v = co.x * inv, co.y * inv
                elif ax >= ay:
                    s = 1.0 if n.x >= 0 else -1.0
                    u, v = s * co.y * inv, co.z * inv
                else:
                    s = 1.0 if n.y < 0 else -1.0
                    u, v = s * co.x * inv, co.z * inv
                loop[uv_layer].uv = (u, v)

    def add_box(
        self,
        p_min: tuple[float, float, float] | Vector,
        p_max: tuple[float, float, float] | Vector,
        mat: bpy.types.Material,
        bevel: float = 0.0,
        uv_scale: float = 1.6,
    ) -> list[bmesh.types.BMFace]:
        v0 = Vector(p_min)
        v1 = Vector(p_max)
        size = v1 - v0
        if size.x <= 1e-6 or size.y <= 1e-6 or size.z <= 1e-6:
            return []
        center = (v0 + v1) * 0.5
        return self.add_oriented_box(center, size, mat=mat, bevel=bevel, uv_scale=uv_scale)

    def add_oriented_box(
        self,
        center: tuple[float, float, float] | Vector,
        size: tuple[float, float, float] | Vector,
        mat: bpy.types.Material,
        rot_matrix: Matrix | None = None,
        yaw: float = 0.0,
        bevel: float = 0.0,
        uv_scale: float = 1.6,
        fit_uv_front: bool = False,
        fit_uv_top: bool = False,
    ) -> list[bmesh.types.BMFace]:
        sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
        if sx <= 1e-6 or sy <= 1e-6 or sz <= 1e-6:
            return []

        m_idx = self.mat_slot(mat)
        tmp = bmesh.new()
        bmesh.ops.create_cube(tmp, size=1.0)

        scale_m = Matrix.Diagonal((sx, sy, sz, 1.0))
        if rot_matrix is not None:
            rot_m = rot_matrix.to_4x4()
        elif abs(yaw) > 1e-7:
            rot_m = Matrix.Rotation(yaw, 4, "Z")
        else:
            rot_m = Matrix.Identity(4)
        trans_m = Matrix.Translation(Vector(center))
        xform = trans_m @ rot_m @ scale_m
        bmesh.ops.transform(tmp, matrix=xform, verts=tmp.verts[:])

        if bevel > 1e-5:
            max_bev = min(sx, sy, sz) * 0.32
            bev_amt = min(bevel, max_bev)
            bmesh.ops.bevel(
                tmp,
                geom=tmp.edges[:],
                offset=bev_amt,
                offset_type="OFFSET",
                segments=1,
                profile=0.5,
                affect="EDGES",
            )

        vmap = {v: self.bm.verts.new(v.co) for v in tmp.verts}
        faces: list[bmesh.types.BMFace] = []
        for tf in tmp.faces:
            nf = self.bm.faces.new([vmap[v] for v in tf.verts])
            nf.material_index = m_idx
            nf.smooth = False
            nf.normal_update()
            faces.append(nf)
        tmp.free()

        if fit_uv_front:
            inv_xform = (trans_m @ rot_m).inverted_safe()
            uv_layer = self.uv_layer
            for f in faces:
                for loop in f.loops:
                    loc = inv_xform @ loop.vert.co
                    u = (loc.x / sx) + 0.5
                    v = (loc.z / sz) + 0.5
                    loop[uv_layer].uv = (u, v)
        elif fit_uv_top:
            inv_xform = (trans_m @ rot_m).inverted_safe()
            uv_layer = self.uv_layer
            for f in faces:
                for loop in f.loops:
                    loc = inv_xform @ loop.vert.co
                    u = (loc.x / sx) + 0.5
                    v = (loc.y / sy) + 0.5
                    loop[uv_layer].uv = (u, v)
        else:
            self._assign_triplanar_uv(faces, uv_scale)
        return faces

    def add_prism(
        self,
        profile_2d: Sequence[tuple[float, float]],
        origin: Vector,
        axis_u: Vector,
        axis_v: Vector,
        axis_w: Vector,
        length: float,
        mat: bpy.types.Material,
        uv_scale: float = 1.6,
        cap_ends: bool = True,
    ) -> list[bmesh.types.BMFace]:
        """Extrude a 2D polygon [(u, v), ...] in plane (origin + u*axis_u + v*axis_v) along axis_w by length."""
        if len(profile_2d) < 3 or abs(length) <= 1e-6:
            return []
        m_idx = self.mat_slot(mat)
        au = axis_u.normalized()
        av = axis_v.normalized()
        aw = axis_w.normalized()

        # Ensure profile winding creates outward normals
        area2 = 0.0
        n_pts = len(profile_2d)
        for i in range(n_pts):
            x0, y0 = profile_2d[i]
            x1, y1 = profile_2d[(i + 1) % n_pts]
            area2 += (x0 * y1 - x1 * y0)
        pts = list(profile_2d)
        # Cross product (au x av) dot aw determines right-handedness
        handed = au.cross(av).dot(aw) * (1.0 if length > 0 else -1.0)
        if area2 * handed < 0:
            pts.reverse()

        v_start = [self.bm.verts.new(origin + au * u + av * v) for u, v in pts]
        v_end = [self.bm.verts.new(origin + au * u + av * v + aw * length) for u, v in pts]

        faces: list[bmesh.types.BMFace] = []
        for i in range(n_pts):
            j = (i + 1) % n_pts
            f = self.bm.faces.new((v_start[i], v_start[j], v_end[j], v_end[i]))
            f.material_index = m_idx
            faces.append(f)

        if cap_ends:
            f0 = self.bm.faces.new(list(reversed(v_start)))
            f1 = self.bm.faces.new(v_end)
            f0.material_index = m_idx
            f1.material_index = m_idx
            faces.extend([f0, f1])

        self.bm.normal_update()
        self._assign_triplanar_uv(faces, uv_scale)
        return faces

    def add_mitered_profile(
        self,
        profile_wz: Sequence[tuple[float, float]],
        verts_xy: Sequence[Vector],
        mat: bpy.types.Material,
        closed: bool = False,
        uv_scale: float = 1.6,
    ) -> list[bmesh.types.BMFace]:
        """Sweep a 2D (w_outward, z) molding profile along a CCW vertex chain with exact corner miters."""
        n_v = len(verts_xy)
        n_p = len(profile_wz)
        if n_v < 2 or n_p < 3:
            return []
        m_idx = self.mat_slot(mat)

        def seg_out_normal(pa: Vector, pb: Vector) -> Vector:
            d = Vector((pb.x - pa.x, pb.y - pa.y, 0.0)).normalized()
            return Vector((d.y, -d.x, 0.0))

        miters: list[Vector] = []
        for k in range(n_v):
            if closed:
                n_prev = seg_out_normal(verts_xy[(k - 1) % n_v], verts_xy[k])
                n_next = seg_out_normal(verts_xy[k], verts_xy[(k + 1) % n_v])
                denom = max(1.0 + n_prev.dot(n_next), 0.25)
                miters.append((n_prev + n_next) / denom)
            else:
                if k == 0:
                    miters.append(seg_out_normal(verts_xy[0], verts_xy[1]))
                elif k == n_v - 1:
                    miters.append(seg_out_normal(verts_xy[n_v - 2], verts_xy[n_v - 1]))
                else:
                    n_prev = seg_out_normal(verts_xy[k - 1], verts_xy[k])
                    n_next = seg_out_normal(verts_xy[k], verts_xy[k + 1])
                    denom = max(1.0 + n_prev.dot(n_next), 0.25)
                    miters.append((n_prev + n_next) / denom)

        tmp = bmesh.new()
        rings: list[list[bmesh.types.BMVert]] = []
        for k in range(n_v):
            pk = verts_xy[k]
            mk = miters[k]
            ring = [tmp.verts.new((pk.x + mk.x * w, pk.y + mk.y * w, z)) for w, z in profile_wz]
            rings.append(ring)

        n_segs = n_v if closed else (n_v - 1)
        for k in range(n_segs):
            r0 = rings[k]
            r1 = rings[(k + 1) % n_v]
            for i in range(n_p):
                j = (i + 1) % n_p
                tmp.faces.new((r0[i], r0[j], r1[j], r1[i]))

        if not closed:
            tmp.faces.new(list(reversed(rings[0])))
            tmp.faces.new(rings[-1])

        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces[:])
        vmap = {v: self.bm.verts.new(v.co) for v in tmp.verts}
        faces: list[bmesh.types.BMFace] = []
        for tf in tmp.faces:
            nf = self.bm.faces.new([vmap[v] for v in tf.verts])
            nf.material_index = m_idx
            nf.smooth = False
            nf.normal_update()
            faces.append(nf)
        tmp.free()

        self._assign_triplanar_uv(faces, uv_scale)
        return faces

    def add_cylinder(
        self,
        p0: tuple[float, float, float] | Vector,
        p1: tuple[float, float, float] | Vector,
        radius: float,
        mat: bpy.types.Material,
        segments: int = 12,
        cap_ends: bool = True,
        smooth: bool = True,
        uv_scale: float = 1.0,
    ) -> list[bmesh.types.BMFace]:
        v0 = Vector(p0)
        v1 = Vector(p1)
        vec = v1 - v0
        length = vec.length
        if length <= 1e-6 or radius <= 1e-6:
            return []

        m_idx = self.mat_slot(mat)
        tmp = bmesh.new()
        bmesh.ops.create_cone(
            tmp,
            cap_ends=cap_ends,
            cap_tris=False,
            segments=segments,
            radius1=radius,
            radius2=radius,
            depth=length,
        )
        z_dir = vec.normalized()
        rot_q = Vector((0.0, 0.0, 1.0)).rotation_difference(z_dir)
        mid = (v0 + v1) * 0.5
        xform = Matrix.Translation(mid) @ rot_q.to_matrix().to_4x4()
        bmesh.ops.transform(tmp, matrix=xform, verts=tmp.verts[:])

        vmap = {v: self.bm.verts.new(v.co) for v in tmp.verts}
        faces: list[bmesh.types.BMFace] = []
        for tf in tmp.faces:
            nf = self.bm.faces.new([vmap[v] for v in tf.verts])
            nf.material_index = m_idx
            nf.smooth = smooth and (len(tf.verts) == 4)
            nf.normal_update()
            faces.append(nf)
        tmp.free()

        self._assign_triplanar_uv(faces, uv_scale)
        return faces

    def add_pipe_run(
        self,
        points: Sequence[tuple[float, float, float] | Vector],
        radius: float,
        mat: bpy.types.Material,
        segments: int = 10,
        elbow_collar: bool = True,
    ) -> None:
        pts = [Vector(p) for p in points]
        for i in range(len(pts) - 1):
            self.add_cylinder(pts[i], pts[i + 1], radius=radius, mat=mat, segments=segments, cap_ends=True)
            if elbow_collar and 0 < i < len(pts) - 1:
                d_prev = (pts[i] - pts[i - 1]).normalized()
                d_next = (pts[i + 1] - pts[i]).normalized()
                self.add_cylinder(
                    pts[i] - d_prev * (radius * 1.15),
                    pts[i] + d_prev * (radius * 0.45),
                    radius=radius * 1.16,
                    mat=mat,
                    segments=segments,
                )
                self.add_cylinder(
                    pts[i] - d_next * (radius * 0.45),
                    pts[i] + d_next * (radius * 1.15),
                    radius=radius * 1.16,
                    mat=mat,
                    segments=segments,
                )

    def add_thick_wall_with_openings(
        self,
        p_start: Vector,
        p_end: Vector,
        z_bottom: float,
        z_top: float,
        thickness: float,
        openings: Sequence[tuple[float, float, float, float]],
        mat_outer: bpy.types.Material,
        mat_inner: bpy.types.Material | None = None,
        mat_reveal: bpy.types.Material | None = None,
        uv_scale: float = 1.6,
    ) -> None:
        """Build a 100% manifold quad 3D structural wall with exact rectangular window/door cutouts.

        - Outer wall surface runs along p_start -> p_end from z_bottom to z_top.
        - Outward normal is cross(u_dir, +Z) so clockwise/CCW order follows:
          if wall runs left-to-right when viewed from outside, outward normal = u_dir.cross(Z)?
          Wait: if viewed from outside (-Y looking +Y), left is -X, right is +X -> u_dir = (+1, 0, 0).
          (+1, 0, 0).cross((0, 0, 1)) = (0, -1, 0) = OUTWARD!
        - Inner wall surface sits at -out_normal * thickness.
        - `openings` is a list of (u0, u1, z0, z1) in meters along [0, length] x [z_bottom, z_top].
        """
        wall_vec = p_end - p_start
        wall_vec.z = 0.0
        length = wall_vec.length
        if length <= 1e-5 or z_top <= z_bottom + 1e-5:
            return

        u_dir = wall_vec.normalized()
        z_dir = Vector((0.0, 0.0, 1.0))
        out_n = u_dir.cross(z_dir).normalized()

        m_out = self.mat_slot(mat_outer)
        m_in = self.mat_slot(mat_inner or mat_outer)
        m_rev = self.mat_slot(mat_reveal or mat_outer)

        # Clamp openings strictly inside wall bounds
        clean_ops: list[tuple[float, float, float, float]] = []
        for u0, u1, v0, v1 in openings:
            cu0 = max(0.0, min(length, min(u0, u1)))
            cu1 = max(0.0, min(length, max(u0, u1)))
            cv0 = max(z_bottom, min(z_top, min(v0, v1)))
            cv1 = max(z_bottom, min(z_top, max(v0, v1)))
            if cu1 - cu0 > 1e-4 and cv1 - cv0 > 1e-4:
                clean_ops.append((cu0, cu1, cv0, cv1))

        us = sorted({0.0, round(length, 6)} | {round(op[0], 6) for op in clean_ops} | {round(op[1], 6) for op in clean_ops})
        vs = sorted({round(z_bottom, 6), round(z_top, 6)} | {round(op[2], 6) for op in clean_ops} | {round(op[3], 6) for op in clean_ops})

        # Filter near-duplicate splits
        u_grid = [us[0]]
        for val in us[1:]:
            if val - u_grid[-1] > 1e-4:
                u_grid.append(val)
        v_grid = [vs[0]]
        for val in vs[1:]:
            if val - v_grid[-1] > 1e-4:
                v_grid.append(val)

        nu = len(u_grid) - 1
        nv = len(v_grid) - 1

        def is_solid(i: int, j: int) -> bool:
            if i < 0 or i >= nu or j < 0 or j >= nv:
                return False
            um = 0.5 * (u_grid[i] + u_grid[i + 1])
            vm = 0.5 * (v_grid[j] + v_grid[j + 1])
            for ou0, ou1, ov0, ov1 in clean_ops:
                if (ou0 + 1e-5) < um < (ou1 - 1e-5) and (ov0 + 1e-5) < vm < (ov1 - 1e-5):
                    return False
            return True

        # Create shared vertex grid on outer (w=0) and inner (w=-thickness) planes
        v_outer: dict[tuple[int, int], bmesh.types.BMVert] = {}
        v_inner: dict[tuple[int, int], bmesh.types.BMVert] = {}

        def get_vo(iu: int, iv: int) -> bmesh.types.BMVert:
            key = (iu, iv)
            if key not in v_outer:
                pt = p_start + u_dir * u_grid[iu] + z_dir * (v_grid[iv] - p_start.z)
                v_outer[key] = self.bm.verts.new(pt)
            return v_outer[key]

        def get_vi(iu: int, iv: int) -> bmesh.types.BMVert:
            key = (iu, iv)
            if key not in v_inner:
                pt = p_start + u_dir * u_grid[iu] + z_dir * (v_grid[iv] - p_start.z) - out_n * thickness
                v_inner[key] = self.bm.verts.new(pt)
            return v_inner[key]

        created_faces: list[bmesh.types.BMFace] = []
        inv_uv = 1.0 / max(uv_scale, 1e-5)
        uv_layer = self.uv_layer

        for i in range(nu):
            for j in range(nv):
                if not is_solid(i, j):
                    continue

                # Outer quad (normal = +out_n: bottom-left -> bottom-right -> top-right -> top-left)
                fo = self.bm.faces.new((get_vo(i, j), get_vo(i + 1, j), get_vo(i + 1, j + 1), get_vo(i, j + 1)))
                fo.material_index = m_out
                for lp, (uu, vv) in zip(
                    fo.loops,
                    [
                        (u_grid[i], v_grid[j]),
                        (u_grid[i + 1], v_grid[j]),
                        (u_grid[i + 1], v_grid[j + 1]),
                        (u_grid[i], v_grid[j + 1]),
                    ],
                ):
                    lp[uv_layer].uv = (uu * inv_uv, vv * inv_uv)

                # Inner quad (normal = -out_n)
                fi = self.bm.faces.new((get_vi(i, j), get_vi(i, j + 1), get_vi(i + 1, j + 1), get_vi(i + 1, j)))
                fi.material_index = m_in
                created_faces.append(fi)

                # Left boundary / right jamb of opening (i - 1 is empty)
                if not is_solid(i - 1, j):
                    fl = self.bm.faces.new((get_vi(i, j), get_vo(i, j), get_vo(i, j + 1), get_vi(i, j + 1)))
                    fl.material_index = m_rev
                    created_faces.append(fl)

                # Right boundary / left jamb of opening (i + 1 is empty)
                if not is_solid(i + 1, j):
                    fr = self.bm.faces.new((get_vo(i + 1, j), get_vi(i + 1, j), get_vi(i + 1, j + 1), get_vo(i + 1, j + 1)))
                    fr.material_index = m_rev
                    created_faces.append(fr)

                # Bottom boundary / head lintel soffit of opening below (j - 1 is empty)
                if not is_solid(i, j - 1):
                    fb = self.bm.faces.new((get_vi(i, j), get_vi(i + 1, j), get_vo(i + 1, j), get_vo(i, j)))
                    fb.material_index = m_rev
                    created_faces.append(fb)

                # Top boundary / sill bed of opening above (j + 1 is empty)
                if not is_solid(i, j + 1):
                    ft = self.bm.faces.new((get_vo(i, j + 1), get_vo(i + 1, j + 1), get_vi(i + 1, j + 1), get_vi(i, j + 1)))
                    ft.material_index = m_rev
                    created_faces.append(ft)

        self.bm.normal_update()
        self._assign_triplanar_uv(created_faces, uv_scale)

    def build_object(self, collection: bpy.types.Collection | None = None) -> bpy.types.Object:
        """Finalize BMesh: remove near-zero doubles, recalculate outward normals, create Object."""
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts[:], dist=1e-5)
        bmesh.ops.dissolve_degenerate(self.bm, dist=1e-5, edges=self.bm.edges[:])
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        self.bm.normal_update()

        uv_layer = self.bm.loops.layers.uv.verify()
        missing_uv_faces = [
            f for f in self.bm.faces
            if all(abs(lp[uv_layer].uv.x) < 1e-6 and abs(lp[uv_layer].uv.y) < 1e-6 for lp in f.loops)
        ]
        if missing_uv_faces:
            self._assign_triplanar_uv(missing_uv_faces, 2.0)

        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()

        for mat in self.materials:
            mesh.materials.append(mat)

        obj = bpy.data.objects.new(self.name, mesh)
        target_col = collection or bpy.context.scene.collection
        target_col.objects.link(obj)
        return obj
