#!/usr/bin/env python3
"""Animation extension for Blender Vision — full frame x angle capture for 3D animation.

Run with a Python environment containing `bpy`, `numpy`, and Pillow (e.g. the `bpy`
PyPI wheel, or Blender's bundled Python), in the directory beside `blender_vision`.

Upgraded for 3D animation review:
  * `--orbit N` / `--all-angles` generate full 360-degree azimuth + elevation coverage
    ("all frames from all angles you need").
  * `--stable-camera` (default) locks one tight union-bbox camera across the whole
    animation so scale and ground contact can be judged frame to frame.
  * Loads `.blend`, `.glb`, `.gltf`, or `.fbx`; auto-selects the active/last Action.
  * Writes every frame x angle PNG, per-frame multi-angle sheets, a master summary
    contact sheet, `animation_report.json` (complete image manifest + measurements),
    and `frames_manifest.csv`.

Original options from ANIMATION_GUIDE.md remain backwards compatible.
"""
import argparse
import csv
import fnmatch
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import bpy
from mathutils import Vector
from PIL import Image, ImageDraw

from blender_vision import blender_harness as bv


def frames_parse(text, end, step=1, start=0):
    if text == 'all':
        if step <= 0:
            raise ValueError('--step must be positive')
        vals = [round(start + i * step, 8) for i in range(int(math.floor((end - start) / step)) + 1)]
        return vals + ([end] if end - vals[-1] > 1e-6 else [])
    out = []
    for token in text.split(','):
        v = token.split(':')
        if len(v) == 1:
            out.append(float(v[0]))
        elif len(v) in (2, 3):
            a, b = map(float, v[:2])
            s = float(v[2]) if len(v) == 3 else 1
            if s <= 0 or b < a:
                raise ValueError('Bad frame range ' + token)
            out.extend([round(a + i * s, 8) for i in range(int(math.floor((b - a) / s)) + 1)])
        else:
            raise ValueError('Bad frame expression ' + token)
    return out


def angle_specs(args):
    """Build the requested camera angle list (named views, custom az:el, orbit, all-angles)."""
    view_text = args.views
    if not view_text and not args.orbit:
        view_text = 'orbit8'
    tokens = [t.strip() for t in view_text.split(',') if t.strip()]
    special = {t.lower() for t in tokens} & {'all_angles', 'all-angles', 'full360',
                                             'orbit4', 'orbit6', 'orbit8', 'orbit12', 'orbit16'}
    specs = []
    for tok in tokens:
        tl = tok.lower()
        if tl in ('all_angles', 'all-angles', 'full360'):
            specs.extend(orbit_specs(8, [0, 20, 45]))
            specs.append(bv._parse_view_spec('top'))
            specs.append(bv._parse_view_spec('bottom'))
        elif tl.startswith('orbit') and tl[5:].isdigit():
            specs.extend(orbit_specs(int(tl[5:]), None))
        elif tl.startswith('orbit'):
            raise ValueError('Unknown view shorthand: ' + tok)
        else:
            specs.append(bv._parse_view_spec(tok))
    if args.orbit and not special:
        specs.extend(orbit_specs(args.orbit, args.elevations_list))
    elif args.orbit and special:
        # explicit --orbit augments shorthand views
        specs.extend(orbit_specs(args.orbit, args.elevations_list))
    # deduplicate by (az, el, name)
    seen, unique = set(), []
    for s in specs:
        key = (round(float(s['az']), 3), round(float(s['el']), 3), s['name'])
        if key not in seen:
            seen.add(key)
            unique.append(s)
    return unique


def orbit_specs(n, elevations):
    if n < 1:
        raise ValueError('--orbit must be >= 1')
    if elevations is None:
        elevations = [args_default_elevation()]
    specs = []
    for el in elevations:
        for k in range(n):
            az = (k * 360.0 / n) % 360.0
            if az > 180.0:
                az -= 360.0
            name = f'az{az:05.1f}_el{el:04.1f}'.replace('.', 'p')
            specs.append({'name': name, 'az': az, 'el': float(el), 'ortho_eligible': False})
    return specs


def args_default_elevation():
    return 20.0


def load_source(path):
    suffix = Path(path).suffix.lower()
    if suffix == '.blend':
        bpy.ops.wm.open_mainfile(filepath=str(path))
    elif suffix in ('.glb', '.gltf'):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif suffix == '.fbx':
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(path))
    else:
        raise ValueError('Unsupported source format: ' + suffix)


def pick_clip(arm, name):
    if name and name.lower() != 'auto':
        if name not in bpy.data.actions:
            raise ValueError('Clip not found; available: ' + ', '.join(a.name for a in bpy.data.actions))
        return bpy.data.actions[name]
    if arm.animation_data and arm.animation_data.action:
        return arm.animation_data.action
    if bpy.data.actions:
        return bpy.data.actions[-1]
    raise ValueError('No animation Action found in source')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', help='.blend, .glb, .gltf or .fbx')
    p.add_argument('--clip', default='auto', help='Action name, or "auto" for active/last action')
    p.add_argument('--frames', default='all', help='all | 2,3.5,8:16:2 (frame coordinates at Blender FPS)')
    p.add_argument('--step', type=float, default=1.0, help='frame sampling step when --frames all')
    p.add_argument('--stride', type=float, default=None, help='alias for --step')
    p.add_argument('--views', default='', help='named views / az:el / orbit8 / all_angles')
    p.add_argument('--orbit', type=int, default=0, help='number of evenly spaced azimuths around 360 deg')
    p.add_argument('--elevations', default='20', help='comma-separated elevations for --orbit')
    p.add_argument('--focus', default='', help='comma separated fnmatch patterns for bone/vertex groups')
    p.add_argument('--threshold', type=float, default=.22, help='minimum summed focus-group weight')
    p.add_argument('--ground', type=float, default=None, help='world-space z of intended floor')
    p.add_argument('--size', type=int, default=440)
    p.add_argument('--samples', type=int, default=12)
    p.add_argument('--output', required=True)
    p.add_argument('--rest-bounds', default='', help='xmin,xmax,ymin,ymax,zmin,zmax in rest-pose world coords')
    p.add_argument('--strain', action='store_true', help='measure local edge-length strain from rest shape')
    p.add_argument('--select-worst', type=int, default=0, help='render worst N frames by p95 strain')
    p.add_argument('--separation', type=float, default=2.0)
    p.add_argument('--no-render', action='store_true')
    p.add_argument('--ortho', action='store_true')
    p.add_argument('--scene-fps', type=int, default=30)
    p.add_argument('--follow-percentile', type=float, default=72.0,
                   help='follow mode: per-frame body extent percentile that sets the '
                        'constant camera framing (100 = old worst-case framing)')
    p.add_argument('--camera-mode', choices=('follow', 'global', 'per-frame'), default='follow',
                   help='follow: constant scale + follows body center (default); '
                        'global: one union-bbox camera for whole trajectory; '
                        'per-frame: tight re-frame every frame')
    p.add_argument('--stable-camera', dest='camera_mode', action='store_const', const='follow',
                   help='alias for --camera-mode follow (default)')
    p.add_argument('--no-stable-camera', dest='camera_mode', action='store_const', const='per-frame',
                   help='alias for --camera-mode per-frame')
    p.add_argument('--per-frame-sheets', action='store_true', default=True,
                   help='write one all-angles sheet per frame (default)')
    p.add_argument('--no-per-frame-sheets', dest='per_frame_sheets', action='store_false')
    p.add_argument('--max-sheet-frames', type=int, default=24,
                   help='max frames in the master summary sheet')
    args = p.parse_args()
    args.elevations_list = [float(x) for x in args.elevations.split(',') if x.strip()]
    if args.stride is not None:
        args.step = args.stride

    out = Path(args.output).resolve()
    out.mkdir(exist_ok=True, parents=True)
    load_source(str(Path(args.source).resolve()))
    scene = bpy.context.scene
    scene.render.fps = args.scene_fps
    armatures = [o for o in scene.objects if o.type == 'ARMATURE']
    if not armatures:
        raise ValueError('No ARMATURE found in source')
    arm = max(armatures, key=lambda o: len(o.data.bones))
    meshes = [o for o in scene.objects if o.type == 'MESH' and len(o.data.vertices) > 100]
    if not meshes:
        raise ValueError('No skinned MESH found in source')
    mesh = max(meshes, key=lambda o: len(o.data.vertices))
    if arm.animation_data:
        for t in arm.animation_data.nla_tracks:
            t.mute = True
    act = pick_clip(arm, args.clip)
    arm.animation_data_create()
    arm.animation_data.action = act
    last = float(act.frame_range[1])
    start = math.floor(float(act.frame_range[0]))
    frames = frames_parse(args.frames, last, args.step, start)
    if any(f < min(0, start - 1e-3) or f > last + 1e-5 for f in frames):
        raise ValueError(f'frames must lie in [{start},{last}]')

    patterns = [x.strip() for x in args.focus.split(',') if x.strip()]
    match = [g for g in mesh.vertex_groups if any(fnmatch.fnmatchcase(g.name, s) for s in patterns)]
    mids = set(g.index for g in match)
    if patterns and not match:
        raise ValueError('No vertex groups match ' + args.focus)
    inds = np.arange(len(mesh.data.vertices), dtype=np.int32)
    if patterns:
        inds = np.array([v.index for v in mesh.data.vertices
                         if sum(x.weight for x in v.groups if x.group in mids) >= args.threshold],
                        dtype=np.int32)
        if len(inds) < 3:
            raise ValueError('Focus matched fewer than 3 vertices')
    rest = np.empty(len(mesh.data.vertices) * 3, np.float32)
    mesh.data.vertices.foreach_get('co', rest)
    rest = rest.reshape(-1, 3)
    R = np.array(mesh.matrix_world)
    rest = rest @ R[:3, :3].T + R[:3, 3]
    if args.rest_bounds:
        bounds = [float(z) for z in args.rest_bounds.split(',')]
        if len(bounds) != 6:
            raise ValueError('--rest-bounds requires six comma-separated numbers')
        keep = np.ones(len(rest), dtype=bool)
        for axis in range(3):
            keep &= (rest[:, axis] >= bounds[2 * axis]) & (rest[:, axis] <= bounds[2 * axis + 1])
        inds = inds[keep[inds]]
        if len(inds) < 3:
            raise ValueError('rest bounds matched fewer than 3 vertices')
    edge_ids = edge_lengths = None
    if args.strain:
        edges = np.empty(len(mesh.data.edges) * 2, np.int32)
        mesh.data.edges.foreach_get('vertices', edges)
        edges = edges.reshape(-1, 2)
        keep = np.zeros(len(rest), dtype=bool)
        keep[inds] = True
        edge_ids = edges[keep[edges[:, 0]] & keep[edges[:, 1]]]
        edge_lengths = np.linalg.norm(rest[edge_ids[:, 0]] - rest[edge_ids[:, 1]], axis=1)
        valid = edge_lengths > 1e-6
        edge_ids, edge_lengths = edge_ids[valid], edge_lengths[valid]
        if not len(edge_ids):
            raise ValueError('No nonzero rest edges inside selection')
    if args.select_worst and not args.strain:
        raise ValueError('--select-worst requires --strain')

    dg = bpy.context.evaluated_depsgraph_get()

    def evaluate(frame):
        scene.frame_set(int(math.floor(frame)), subframe=frame - math.floor(frame))
        ev = mesh.evaluated_get(dg)
        m = ev.to_mesh()
        co = np.empty(len(m.vertices) * 3, np.float32)
        m.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        M = np.array(ev.matrix_world)
        world = co @ M[:3, :3].T + M[:3, 3]
        ev.to_mesh_clear()
        return world

    def strain(world):
        lengths = np.linalg.norm(world[edge_ids[:, 0]] - world[edge_ids[:, 1]], axis=1)
        err = np.abs(lengths / edge_lengths - 1)
        return {'edge_count': len(err), 'mean': float(np.mean(err)),
                'p95': float(np.quantile(err, .95)), 'max': float(np.max(err))}

    # pre-screen frames for worst strain if requested
    ranking = []
    if args.select_worst:
        ranking = sorted([{'frame': f, **strain(evaluate(f))} for f in frames],
                         key=lambda x: x['p95'], reverse=True)
        selected = []
        for entry in ranking:
            if all(abs(entry['frame'] - f) >= args.separation for f in selected):
                selected.append(entry['frame'])
            if len(selected) >= args.select_worst:
                break
        frames = sorted(selected)
        print('AUTOSELECTED', frames, flush=True)

    specs = angle_specs(args)
    if not specs:
        raise ValueError('No camera angles requested')

    # Evaluate all frames once; derive constant-scale framing from the whole clip
    evaluated = {f: evaluate(f) for f in frames}
    stable_center = stable_points = None
    follow_half = None
    follow_proj = None
    if args.camera_mode in ('follow', 'global') and not args.no_render:
        lows = np.array([evaluated[f][inds].min(0) for f in frames])
        highs = np.array([evaluated[f][inds].max(0) for f in frames])
        if args.camera_mode == 'global':
            lo, hi = lows.min(0), highs.max(0)
            ctr = (lo + hi) / 2
            stable_center = Vector(ctr.tolist())
            stable_points = [Vector((x, y, z)) for x in (lo[0], hi[0])
                             for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        else:
            # Screen-space constant framing: fit the *projected* body extents, so
            # depth (a long stride) does not push the camera back and shrink the
            # character. Each angle gets its own constant frame for the whole clip.
            pct = float(np.clip(getattr(args, 'follow_percentile', 100.0), 1.0, 100.0))
            follow_proj = {}
            for spec in specs:
                right, up, _fwd = bv._camera_basis(float(spec['az']), float(spec['el']))
                rv = np.array([right.x, right.y, right.z])
                uv = np.array([up.x, up.y, up.z])
                hx, hy = [], []
                for f in frames:
                    v = np.asarray(evaluated[f])[inds]
                    px, py = v @ rv, v @ uv
                    hx.append((px.max() - px.min()) / 2.0)
                    hy.append((py.max() - py.min()) / 2.0)
                h = max(float(np.percentile(hx, pct)), float(np.percentile(hy, pct))) * 1.10
                follow_proj[spec['name']] = (right, up, h)

    if not args.no_render:
        bv._configure_render_engine(scene, {'width': args.size, 'height': args.size,
                                            'samples': args.samples, 'denoise': False,
                                            'threads': 2, 'background': 'dark'})
        scene.cycles.max_bounces = 3
        bv._setup_studio_world(scene, 'dark')
        bv._setup_studio_lights(scene, Vector((0, 0, .9)), 1.8, 'dark')
        cam_data = bpy.data.cameras.new('BV_AnimationCamera')
        cam = bpy.data.objects.new('BV_AnimationCamera', cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam

    results, images, per_frame_images = [], [], {}
    for frame in frames:
        scene.frame_set(int(math.floor(frame)), subframe=frame - math.floor(frame))
        world = evaluated[frame]
        roi = world[inds]
        lo, hi = roi.min(0), roi.max(0)
        ctr = (lo + hi) / 2
        item = {'frame': frame, 'time_sec': round(frame / args.scene_fps, 6),
                'bbox_min': lo.tolist(), 'bbox_max': hi.tolist(),
                'model_min_z': float(world[:, 2].min()), 'focus_min_z': float(lo[2]), 'views': []}
        if args.ground is not None:
            item.update({'ground_z': args.ground,
                         'focus_ground_clearance': float(lo[2] - args.ground),
                         'model_ground_clearance': float(world[:, 2].min() - args.ground)})
        if args.strain:
            item['surface_strain'] = strain(world)
        if not args.no_render:
            if follow_proj is not None:
                center = Vector(ctr.tolist())
                points = None
            elif follow_half is not None:
                center = Vector(ctr.tolist())
                points = [Vector((center.x + sx * follow_half[0],
                                  center.y + sy * follow_half[1],
                                  center.z + sz * follow_half[2]))
                          for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
            else:
                points = stable_points if stable_points is not None else [
                    Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
                center = stable_center if stable_center is not None else Vector(ctr.tolist())
            for spec in specs:
                use_points = points
                if follow_proj is not None:
                    right, up, h = follow_proj[spec['name']]
                    use_points = [center + right * sx * h + up * sy * h
                                  for sx in (-1, 1) for sy in (-1, 1)]
                camera = bv._position_camera_tight(cam, center, use_points, float(spec['az']),
                                                   float(spec['el']), 1,
                                                   args.ortho or bool(spec.get('ortho_eligible')),
                                                   52, .79, 1)
                label = re.sub(r'[^A-Za-z0-9_-]', '_', spec['name'])
                filename = f'f{frame:08.3f}_{label}.png'
                path = out / filename
                scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True)
                entry = {'name': spec['name'], 'azimuth': spec['az'], 'elevation': spec['el'],
                         'image': filename, 'camera': camera}
                item['views'].append(entry)
                images.append((path, frame, spec['name']))
                per_frame_images.setdefault(frame, []).append((path, spec['name']))
        results.append(item)
        print('AUDITED', act.name, frame, flush=True)

    report = {'source': str(Path(args.source).resolve()), 'clip': act.name,
              'frame_range': [start, last], 'fps': args.scene_fps,
              'frames_captured': frames, 'angle_count': len(specs),
              'angles': specs, 'views_requested': args.views or 'orbit8',
              'camera_mode': args.camera_mode,
              'focus': args.focus, 'matched_groups': [g.name for g in match],
              'vertex_count': int(len(inds)), 'ground': args.ground,
              'rest_bounds': args.rest_bounds, 'strain_ranking': ranking, 'samples': results}
    (out / 'animation_report.json').write_text(json.dumps(report, indent=2))
    with (out / 'frames_manifest.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['frame', 'time_sec', 'view', 'azimuth', 'elevation', 'image', 'camera'])
        for item in results:
            for v in item['views']:
                w.writerow([item['frame'], item['time_sec'], v['name'], v['azimuth'],
                            v['elevation'], v['image'], v['camera']])

    if images:
        cols = min(len(specs), 8)
        thumb = min(args.size, 260)
        def build_sheet(pairs, path, max_frames=None):
            shown = pairs
            if max_frames and len(frames) > max_frames:
                keep = set(np.linspace(0, len(frames) - 1, max_frames, dtype=int).tolist())
                shown = [(p, fr, nm) for (p, fr, nm) in pairs if frames.index(fr) in keep]
            rows = math.ceil(len(shown) / cols)
            sheet = Image.new('RGB', (cols * thumb, rows * (thumb + 22)), '#171e26')
            draw = ImageDraw.Draw(sheet)
            for i, (path_i, frame_i, name_i) in enumerate(shown):
                x, y = (i % cols) * thumb, (i // cols) * (thumb + 22)
                im = Image.open(path_i).convert('RGB').resize((thumb, thumb))
                sheet.paste(im, (x, y + 22))
                draw.text((x + 5, y + 5), f'f{frame_i:g} | {name_i}', fill='white')
            sheet.save(path, quality=90)
        build_sheet(images, out / 'contact_sheet.jpg', args.max_sheet_frames)
        if args.per_frame_sheets:
            sheets_dir = out / 'sheets'
            sheets_dir.mkdir(exist_ok=True)
            for frame, pairs in per_frame_images.items():
                build_sheet([(p, frame, nm) for p, nm in pairs],
                            sheets_dir / f'frame_{frame:08.3f}.jpg')
    print('REPORT', out / 'animation_report.json', flush=True)
    print('IMAGES', len(images), 'FRAMES', len(frames), 'ANGLES', len(specs), flush=True)


if __name__ == '__main__':
    main()
