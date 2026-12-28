"""Face resolution boost: dedicated high-texel-density face texture.

Usage (inside Blender):
  blender --background --python build_facehd.py -- <in.blend> <out.blend> <png_prefix> <subdivide:0/1> <export:0/1>

Pipeline:
 1. (optional) 1-cut subdivision of face-region faces (bmesh; weights interpolate).
 2. Select face+beard-front faces; compute UV islands (UV-continuous components).
 3. Shelf-pack islands (uniform scale) into a dedicated 2048 tile within the
    mesh's single UV layer; faces get material slot 1.
 4. Rasterize all 4 PBR maps from the original atlas into the tile via
    barycentric sampling; edge-dilate background; renormalize normals.
 5. Base color: re-render tile at 512, FSRCNN x4 upscale (cv2 dnn_superres),
    feather-composite inside island mask. Fallback: unsharp-masked bilinear.
 6. New Principled material with the 4 dedicated textures; pack; save; export.
"""
import bpy
import bmesh
import math
import os
import sys
from collections import defaultdict, deque

import numpy as np

TILE = 2048
FSRCNN_MODEL = "/home/user/3d-Human/work/face/models/models/FSRCNN_x4.pb"


def head_weights(obj, mesh):
    hg = obj.vertex_groups.get("head")
    w = np.zeros(len(mesh.vertices), dtype=np.float64)
    if hg:
        gi = hg.index
        for v in mesh.vertices:
            for g in v.groups:
                if g.group == gi:
                    w[v.index] = g.weight
                    break
    return w


def face_center_ok(c):
    return (1.50 <= c.z <= 1.805 and c.y < -0.02 and abs(c.x) < 0.115)


def select_face(mesh, head_w):
    sel = []
    for p in mesh.polygons:
        c = p.center
        if not face_center_ok(c):
            continue
        if p.normal.y > -0.15:
            continue
        hw = float(np.mean([head_w[v] for v in p.vertices]))
        if hw <= 0.5:
            continue
        sel.append(p.index)
    return sel


def subdivide_face(obj, mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    targets = []
    for f in bm.faces:
        c = f.calc_center_median()
        if face_center_ok(c) and f.normal.y < -0.15:
            targets.append(f)
    edges = set()
    for f in targets:
        for e in f.edges:
            edges.add(e)
    print(f"[subdiv] faces={len(targets)} edges={len(edges)}")
    bmesh.ops.subdivide_edges(bm, edges=list(edges), cuts=1, use_grid_fill=True)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    # re-limit any vert with >4 influences to top-4 (renormalized)
    groups = list(obj.vertex_groups)
    fixed = 0
    # collect weights per vert first (reads are cheap; writes only for affected)
    affected = []
    for v in mesh.vertices:
        if len(v.groups) > 4:
            affected.append((v.index, [(g.group, g.weight) for g in v.groups]))
    print(f"[subdiv] verts with >4 influences: {len(affected)}")
    for vi, glist in affected:
        glist.sort(key=lambda t: -t[1])
        keep = glist[:4]
        tot = sum(w for _, w in keep) or 1.0
        for grp in groups:
            grp.remove([vi])
        for gi, w in keep:
            groups[gi].add([vi], float(w / tot), "REPLACE")
        fixed += 1
    print(f"[subdiv] re-limited verts: {fixed}")


def uv_islands(mesh, sel):
    selset = set(sel)
    uvdata = mesh.uv_layers.active.data
    edge_map = defaultdict(list)
    for pi in sel:
        p = mesh.polygons[pi]
        verts = list(p.vertices)
        loops = list(p.loop_indices)
        for a in range(len(verts)):
            v1, v2 = verts[a], verts[(a + 1) % len(verts)]
            key = (min(v1, v2), max(v1, v2))
            edge_map[key].append((pi, loops[a], loops[(a + 1) % len(verts)], v1, v2))
    adj = defaultdict(set)
    for lst in edge_map.values():
        if len(lst) < 2:
            continue
        for i in range(len(lst)):
            for j in range(len(lst)):
                if i == j:
                    continue
                pi1, l1a, l1b, v1, v2 = lst[i]
                pi2, l2a, l2b, w1, w2 = lst[j]
                if v1 not in (w1, w2) or v2 not in (w1, w2):
                    continue
                def uv_at(la, lb, va, vb, target):
                    return uvdata[la].uv if va == target else uvdata[lb].uv
                if ((uv_at(l1a, l1b, v1, v2, v1) - uv_at(l2a, l2b, w1, w2, v1)).length < 1e-6 and
                        (uv_at(l1a, l1b, v1, v2, v2) - uv_at(l2a, l2b, w1, w2, v2)).length < 1e-6):
                    adj[pi1].add(pi2)
    seen = set()
    islands = []
    for pi in sel:
        if pi in seen:
            continue
        comp = []
        dq = deque([pi])
        seen.add(pi)
        while dq:
            cur = dq.popleft()
            comp.append(cur)
            for nb in adj[cur]:
                if nb not in seen:
                    seen.add(nb)
                    dq.append(nb)
        islands.append(comp)
    return islands


def pack_islands(mesh, islands):
    uvdata = mesh.uv_layers.active.data
    boxes = []
    for comp in islands:
        us = []
        vs = []
        for pi in comp:
            for li in mesh.polygons[pi].loop_indices:
                us.append(uvdata[li].uv.x)
                vs.append(uvdata[li].uv.y)
        boxes.append((min(us), min(vs), max(us), max(vs)))
    order = sorted(range(len(islands)), key=lambda i: -(boxes[i][3] - boxes[i][1]))
    rects = [(boxes[i][2] - boxes[i][0], boxes[i][3] - boxes[i][1]) for i in order]
    W = 0.97
    PAD = 0.0025

    def try_pack(scale):
        x = 0.0
        y = 0.0
        row_h = 0.0
        offs = [None] * len(rects)
        for k, (w, h) in enumerate(rects):
            ww, hh = w * scale, h * scale
            if ww > W:
                return None
            if x + ww > W:
                x = 0.0
                y += row_h + PAD
                row_h = 0.0
            if y + hh > W:
                return None
            offs[k] = (x, y)
            x += ww + PAD
            row_h = max(row_h, hh)
        return offs

    lo, hi = 0.2, 40.0
    best = None
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        r = try_pack(mid)
        if r is not None:
            best = (mid, r)
            lo = mid
        else:
            hi = mid
    scale, offs_sorted = best
    offsets = [None] * len(islands)
    transforms = [None] * len(islands)  # (minu, minv, scale, offx, offy)
    for k, isl_idx in enumerate(order):
        ox, oy = offs_sorted[k]
        offsets[isl_idx] = (ox, oy)
        minu, minv, _, _ = boxes[isl_idx]
        transforms[isl_idx] = (minu, minv, scale, ox + 0.015, oy + 0.015)
    print(f"[pack] islands={len(islands)} scale={scale:.2f}x")
    return transforms


def rasterize_coords(mesh, islands, transforms, tile):
    """Return (Umap, Vmap, mask) at `tile` resolution (row 0 = v=0 bottom)."""
    uvdata = mesh.uv_layers.active.data
    U = np.zeros((tile, tile), dtype=np.float32)
    V = np.zeros((tile, tile), dtype=np.float32)
    mask = np.zeros((tile, tile), dtype=bool)
    for isl_idx, comp in enumerate(islands):
        minu, minv, s, ox, oy = transforms[isl_idx]
        for pi in comp:
            p = mesh.polygons[pi]
            loops = list(p.loop_indices)
            old = np.array([[uvdata[li].uv.x, uvdata[li].uv.y] for li in loops], dtype=np.float64)
            new = np.empty_like(old)
            new[:, 0] = (old[:, 0] - minu) * s + ox
            new[:, 1] = (old[:, 1] - minv) * s + oy
            # fan triangulate
            for t in range(1, len(loops) - 1):
                idx = [0, t, t + 1]
                nv = new[idx]
                ov = old[idx]
                x0 = int(max(0, math.floor(nv[:, 0].min() * tile)))
                x1 = int(min(tile - 1, math.ceil(nv[:, 0].max() * tile)))
                y0 = int(max(0, math.floor(nv[:, 1].min() * tile)))
                y1 = int(min(tile - 1, math.ceil(nv[:, 1].max() * tile)))
                if x1 < x0 or y1 < y0:
                    continue
                xs = (np.arange(x0, x1 + 1, dtype=np.float64) + 0.5) / tile
                ys = (np.arange(y0, y1 + 1, dtype=np.float64) + 0.5) / tile
                X, Y = np.meshgrid(xs, ys)
                (ax, ay), (bx, by), (cx, cy) = nv
                den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
                if abs(den) < 1e-14:
                    continue
                b0 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den
                b1 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den
                b2 = 1.0 - b0 - b1
                inside = (b0 >= -1e-9) & (b1 >= -1e-9) & (b2 >= -1e-9)
                if not inside.any():
                    continue
                su = b0 * ov[0, 0] + b1 * ov[1, 0] + b2 * ov[2, 0]
                sv = b0 * ov[0, 1] + b1 * ov[1, 1] + b2 * ov[2, 1]
                subU = U[y0:y1 + 1, x0:x1 + 1]
                subV = V[y0:y1 + 1, x0:x1 + 1]
                subm = mask[y0:y1 + 1, x0:x1 + 1]
                subm[inside] = True
                subU[inside] = su[inside].astype(np.float32)
                subV[inside] = sv[inside].astype(np.float32)
    return U, V, mask


def sample_bilinear(src, U, V):
    """src: (H,W,C) bottom-up float; U,V maps (H,W) -> sampled (H,W,C)."""
    H, W, C = src.shape
    x = np.clip(U * W - 0.5, 0, W - 1.001)
    y = np.clip(V * H - 0.5, 0, H - 1.001)
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    wx = (x - x0)[..., None].astype(np.float32)
    wy = (y - y0)[..., None].astype(np.float32)
    Ia = src[y0, x0]
    Ib = src[y0, x0 + 1]
    Ic = src[y0 + 1, x0]
    Id = src[y0 + 1, x0 + 1]
    return (Ia * (1 - wx) + Ib * wx) * (1 - wy) + (Ic * (1 - wx) + Id * wx) * wy


def dilate_fill(arr, mask, iters=14):
    """arr (H,W,C) float32, mask bool. Propagate filled values into background."""
    filled = mask.copy()
    out = arr.copy()
    for _ in range(iters):
        if filled.all():
            break
        cand = out.copy()
        candm = filled.copy()
        # 4 neighbors via slicing (no wraparound)
        cand[1:, :] = np.where(filled[:-1, :][..., None] & ~filled[1:, :][..., None], out[:-1, :], cand[1:, :])
        candm[1:, :] |= filled[:-1, :]
        cand[:-1, :] = np.where(filled[1:, :][..., None] & ~filled[:-1, :][..., None], out[1:, :], cand[:-1, :])
        candm[:-1, :] |= filled[1:, :]
        cand[:, 1:] = np.where(filled[:, :-1][..., None] & ~filled[:, 1:][..., None], out[:, :-1], cand[:, 1:])
        candm[:, 1:] |= filled[:, :-1]
        cand[:, :-1] = np.where(filled[:, 1:][..., None] & ~filled[:, :-1][..., None], out[:, 1:], cand[:, :-1])
        candm[:, :-1] |= filled[:, 1:]
        out = cand
        filled = candm
    return out, filled


def pyramid_background(arr, mask, block=32):
    H, W, C = arr.shape
    h2, w2 = H // block, W // block
    a = arr[:h2 * block, :w2 * block].reshape(h2, block, w2, block, C)
    m = mask[:h2 * block, :w2 * block].reshape(h2, block, w2, block, 1).astype(np.float32)
    s = (a * m).sum(axis=(1, 3))
    cnt = m.sum(axis=(1, 3))
    glob = (arr[mask].mean(axis=0) if mask.any() else np.zeros(C, dtype=np.float32))
    small = np.where(cnt > 0, s / np.maximum(cnt, 1), glob[None, None, :]).astype(np.float32)
    try:
        import cv2
        bg = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)
    except Exception:
        bg = np.repeat(np.repeat(small, block, axis=0), block, axis=1)[:H, :W]
    return bg.astype(np.float32)


def image_to_array(img):
    n = img.size[0] * img.size[1] * 4
    flat = np.empty(n, dtype=np.float32)
    img.pixels.foreach_get(flat)
    return flat.reshape(img.size[1], img.size[0], 4)


def array_to_image_file(name, arr_rgb, colorspace, out_dir):
    """arr_rgb (H,W,3) float bottom-up -> write PNG, load as FILE image, pack.

    NOTE: bpy.data.images.new() + img.pack() silently no-ops in headless
    bpy-as-module (GENERATED images come back unpacked after reload).
    File-backed images pack reliably; we verify packed_file size.
    """
    from PIL import Image
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, name + ".png")
    a = (np.clip(np.flipud(arr_rgb), 0, 1) * 255).astype(np.uint8)
    Image.fromarray(a).save(path)
    img = bpy.data.images.load(path)
    img.name = name
    img.colorspace_settings.name = colorspace
    img.pack()
    psize = img.packed_file.size if img.packed_file else 0
    print(f"[img] {name} -> {path} packed={bool(img.packed_file)} packed_size={psize}")
    if not img.packed_file:
        raise RuntimeError(f"image {name} failed to pack")
    return img


def build_maps(mesh, islands, transforms, src_arrays):
    """Returns dict role->(TILE,TILE,3) float arrays (base enhanced)."""
    print("[raster] full-res coords...")
    U, V, mask = rasterize_coords(mesh, islands, transforms, TILE)
    print(f"[raster] mask coverage {mask.mean()*100:.1f}%")
    # sample all maps
    sampled = {}
    for role, src in src_arrays.items():
        sampled[role] = sample_bilinear(src, U, V)[:, :, :3]
    # stack for joint dilation: base(3) normal(3) rough(1) metal(1) = 8ch
    stack = np.concatenate([
        sampled["base"], sampled["normal"],
        sampled["rough"][:, :, :1], sampled["metal"][:, :, :1],
    ], axis=2).astype(np.float32)
    stack[~mask] = 0
    bg = pyramid_background(stack, mask)
    filled, filled_mask = dilate_fill(stack, mask, iters=16)
    stack = np.where(filled_mask[..., None], filled, bg)
    out = {
        "base": stack[:, :, 0:3].copy(),
        "normal": stack[:, :, 3:6].copy(),
        "rough": stack[:, :, 6:7].repeat(3, axis=2).copy(),
        "metal": stack[:, :, 7:8].repeat(3, axis=2).copy(),
    }
    # renormalize normals
    n = out["normal"] * 2.0 - 1.0
    ln = np.linalg.norm(n, axis=2, keepdims=True)
    ln[ln == 0] = 1.0
    out["normal"] = (n / ln * 0.5 + 0.5).astype(np.float32)

    # --- base enhancement via FSRCNN on a 512 native-scale tile
    try:
        import cv2
        print("[enhance] FSRCNN path...")
        transforms512 = [(a, b, s / 4.0, ox / 4.0, oy / 4.0) for (a, b, s, ox, oy) in transforms]
        U5, V5, m5 = rasterize_coords(mesh, islands, transforms512, 512)
        base512 = sample_bilinear(src_arrays["base"], U5, V5)[:, :, :3]
        base512[~m5] = 0
        bg5 = pyramid_background(base512.astype(np.float32), m5, block=16)
        f5, fm5 = dilate_fill(base512.astype(np.float32), m5, iters=10)
        base512 = np.where(fm5[..., None], f5, bg5)
        # to cv2: flipud (top-down), RGB->BGR, uint8
        inp = np.flipud(base512)[:, :, ::-1]
        inp8 = (np.clip(inp, 0, 1) * 255).astype(np.uint8)
        sr = cv2.dnn_superres.DnnSuperResImpl_create()
        sr.readModel(FSRCNN_MODEL)
        sr.setModel("fsrcnn", 4)
        up8 = sr.upsample(inp8)  # BGR uint8 2048
        enh = np.flipud(up8[:, :, ::-1]).astype(np.float32) / 255.0
        # Detail-add composite: sampled full-res color stays authoritative;
        # FSRCNN contributes only its high-frequency detail over a plain
        # bilinear upscale of the same 512 tile.
        up512 = cv2.resize(inp, (TILE, TILE), interpolation=cv2.INTER_LINEAR)
        up512 = np.flipud(up512[:, :, ::-1]).astype(np.float32)
        detail = enh - up512
        mf = mask.astype(np.float32)
        feather = cv2.GaussianBlur(mf, (0, 0), sigmaX=2.0)[..., None]
        out["base"] = (out["base"] + feather * detail * 0.8).astype(np.float32)
        print("[enhance] FSRCNN detail-add composite done")
    except Exception as e:
        print(f"[enhance] FSRCNN failed ({e}); unsharp fallback")
        try:
            from PIL import Image, ImageFilter
            im = Image.fromarray((np.flipud(np.clip(out["base"], 0, 1)) * 255).astype(np.uint8))
            im = im.filter(ImageFilter.UnsharpMask(radius=2.5, percent=160, threshold=2))
            out["base"] = np.flipud(np.asarray(im).astype(np.float32) / 255.0)
        except Exception as e2:
            print("[enhance] unsharp failed:", e2)
    # save debug previews
    try:
        from PIL import Image
        os.makedirs("/home/user/3d-Human/work/face/debug", exist_ok=True)
    except Exception:
        pass
    return out


def find_source_images(obj):
    mat = obj.data.materials[0]
    roles = {}
    bsdf = None
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            bsdf = n
    for l in mat.node_tree.links:
        if l.to_node == bsdf:
            role = {"Base Color": "base", "Roughness": "rough", "Metallic": "metal", "Normal": None}.get(l.to_socket.name)
            if l.from_node.type == "TEX_IMAGE":
                if role:
                    roles[role] = l.from_node.image
                else:
                    roles["normal"] = l.from_node.image  # via Normal Map node input color
        if l.to_node.name == "Normal Map" and l.from_node.type == "TEX_IMAGE":
            roles["normal"] = l.from_node.image
    print("[src images]", {k: v.name for k, v in roles.items()})
    return roles


def make_face_material(src_arrays_rgb, orig_mat, tex_dir):
    mat = bpy.data.materials.new("EvilKing_FaceHD")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    # copy scalar defaults from original
    obscdf = [n for n in orig_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
    for inp_name in ("Roughness", "Metallic", "Specular IOR Level", "Base Color"):
        try:
            bsdf.inputs[inp_name].default_value = obscdf.inputs[inp_name].default_value.copy() \
                if hasattr(obscdf.inputs[inp_name].default_value, "copy") else obscdf.inputs[inp_name].default_value
        except Exception:
            pass
    imgs = {}
    for role, cs in (("base", "sRGB"), ("normal", "Non-Color"), ("rough", "Non-Color"), ("metal", "Non-Color")):
        imgs[role] = array_to_image_file(f"FaceHD_{role}", src_arrays_rgb[role], cs, tex_dir)
    def tex_node(img):
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img
        return tn
    nt.links.new(tex_node(imgs["base"]).outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_node(imgs["rough"]).outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(tex_node(imgs["metal"]).outputs["Color"], bsdf.inputs["Metallic"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex_node(imgs["normal"]).outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def export_all(obj, arm_obj, out_blend, do_export):
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=out_blend)
    print("[save]", out_blend, os.path.getsize(out_blend))
    if not do_export:
        return
    base = out_blend.rsplit(".blend", 1)[0]
    glb = base + ".glb"
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_apply=True,
                              export_yup=True, export_skins=True, export_all_influences=False,
                              export_animations=False, export_cameras=False, export_lights=False)
    print("[save]", glb, os.path.getsize(glb))
    fbx = base + ".fbx"
    bpy.ops.export_scene.fbx(filepath=fbx, use_selection=False, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="-Y", axis_up="Z", bake_space_transform=True,
                             object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=True,
                             mesh_smooth_type="FACE", use_subsurf=False, use_armature_deform_only=True,
                             armature_nodetype="NULL", add_leaf_bones=False, bake_anim=False,
                             path_mode="COPY", embed_textures=True)
    print("[save]", fbx, os.path.getsize(fbx))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    src_blend, out_blend, png_prefix = argv[0], argv[1], argv[2]
    do_subdiv = argv[3] == "1"
    do_export = argv[4] == "1"
    bpy.ops.wm.open_mainfile(filepath=src_blend)
    obj = bpy.data.objects["EvilKing"]
    arm_obj = bpy.data.objects["EvilKing_Armature"]
    mesh = obj.data

    roles = find_source_images(obj)
    src_arrays = {role: image_to_array(img)[:, :, :3].copy() for role, img in roles.items()}
    orig_mat = mesh.materials[0]

    if do_subdiv:
        subdivide_face(obj, mesh)

    head_w = head_weights(obj, mesh)
    sel = select_face(mesh, head_w)
    print(f"[select] face faces={len(sel)}")
    islands = uv_islands(mesh, sel)
    print(f"[islands] count={len(islands)}")
    transforms = pack_islands(mesh, islands)

    maps = build_maps(mesh, islands, transforms, src_arrays)

    # debug previews (top-down PNGs)
    try:
        from PIL import Image
        for role in ("base", "normal"):
            a = (np.clip(np.flipud(maps[role]), 0, 1) * 255).astype(np.uint8)
            Image.fromarray(a).save(f"{png_prefix}_{role}.png")
            print("[debug png]", f"{png_prefix}_{role}.png")
    except Exception as e:
        print("[debug png failed]", e)

    # new UVs in primary layer + material slot
    uvdata = mesh.uv_layers.active.data
    tex_dir = os.path.join(os.path.dirname(out_blend), "tex")
    face_mat = make_face_material(maps, orig_mat, tex_dir)
    mesh.materials.append(face_mat)
    face_slot = len(mesh.materials) - 1
    for isl_idx, comp in enumerate(islands):
        minu, minv, s, ox, oy = transforms[isl_idx]
        for pi in comp:
            p = mesh.polygons[pi]
            p.material_index = face_slot
            for li in p.loop_indices:
                uv = uvdata[li].uv
                uv.x = (uv.x - minu) * s + ox
                uv.y = (uv.y - minv) * s + oy
    mesh.update()
    export_all(obj, arm_obj, out_blend, do_export)
    print("[done facehd]")


if __name__ == "__main__":
    main()
