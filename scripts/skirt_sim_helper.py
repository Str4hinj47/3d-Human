"""
Shared smooth cloth-skirt rigging helper (eliminates the vertical thigh.L/thigh.R
center-seam cliff on Walk frames while keeping sleeves/wrists untouched!).
"""


def smooth_skirt_weights(obj, z_top, z_bot, half_w=0.165, max_leg=0.58, split_below_z=None, max_x_base=0.258):
    """
    Replace harsh POLYINTERP_NEAREST thigh.L/thigh.R seams on skirt vertices with a
    smooth C1 cross-fade blended with `hips`.
      +X -> thigh.L,  -X -> thigh.R   (verified on Human_Rig!)
    Leaves waist/torso above z_top and hanging sleeves/wrists (|x| > max_x_base) untouched.
    """
    def ensure_vg(name):
        vg = obj.vertex_groups.get(name)
        if vg is None:
            vg = obj.vertex_groups.new(name=name)
        return vg

    vg_hips = ensure_vg('hips')
    vg_tl = ensure_vg('thigh.L')
    vg_tr = ensure_vg('thigh.R')

    span = max(1e-4, z_top - z_bot)
    # Remove any accidental influence from leg/arm/hand bones on skirt vertices
    all_vgs = list(obj.vertex_groups)

    for v in obj.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        if z > z_top:
            continue
        t = max(0.0, min(1.0, (z_top - z) / span))
        # Stay strictly inside the skirt silhouette so sleeves/hands are NEVER modified!
        if abs(x) > (max_x_base + 0.032 * t):
            continue

        # Smooth transition across top waistband so zero seam under belt
        blend_in = max(0.0, min(1.0, (z_top - z) / 0.055))
        blend_in = blend_in * blend_in * (3.0 - 2.0 * blend_in)

        # Optional narrowing of cross-fade for genuine open riding slits (e.g. ranger_coat lower tails)
        hw = half_w
        if split_below_z is not None and z < split_below_z:
            st = max(0.0, min(1.0, (split_below_z - z) / 0.16))
            st = st * st * (3.0 - 2.0 * st)
            hw = half_w * (1.0 - st) + 0.055 * st

        u = max(-1.0, min(1.0, x / max(0.02, hw)))
        s_left = 0.5 + 0.5 * (u * (1.5 - 0.5 * u * u))  # C1: 0 at -X (thigh.R), 0.5 at x=0, 1 at +X (thigh.L)

        # Gentle continuous cloth stretch: hips anchors the waistband, thighs smoothly guide the hem
        # Use t**0.72 so mid-thigh clears back-kicking legs cleanly during Walk!
        leg_share = max_leg * (t ** 0.72)
        new_hips = 1.0 - leg_share
        new_tl = leg_share * s_left
        new_tr = leg_share * (1.0 - s_left)

        if blend_in >= 0.999:
            for vg in all_vgs:
                vg.remove([v.index])
            if new_hips > 1e-4:
                vg_hips.add([v.index], new_hips, 'REPLACE')
            if new_tl > 1e-4:
                vg_tl.add([v.index], new_tl, 'REPLACE')
            if new_tr > 1e-4:
                vg_tr.add([v.index], new_tr, 'REPLACE')
        else:
            # Blend smoothly with existing upper-hip / spine weights right at the beltline
            existing = {}
            for g in v.groups:
                if g.weight > 1e-4:
                    existing[obj.vertex_groups[g.group].name] = g.weight
            merged = {}
            for name, w in existing.items():
                merged[name] = merged.get(name, 0.0) + w * (1.0 - blend_in)
            merged['hips'] = merged.get('hips', 0.0) + new_hips * blend_in
            merged['thigh.L'] = merged.get('thigh.L', 0.0) + new_tl * blend_in
            merged['thigh.R'] = merged.get('thigh.R', 0.0) + new_tr * blend_in
            for vg in all_vgs:
                vg.remove([v.index])
            for name, w in merged.items():
                if w > 1e-4:
                    ensure_vg(name).add([v.index], w, 'REPLACE')
