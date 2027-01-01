"""Audit the merged deliverable with the user's own tool, every frame, on the shipped bytes.

animation_vision.py is the authority (not my own numpy skinning model): it imports
export/archer/archer_final.glb the way a viewer does, poses it per frame, and reports the lowest
point of the mesh against the Z=0 ground plane. Anything below zero is a foot punching through the
floor, anything above is the character floating.

Writes export/archer/archer_grounding_audit.json: per-clip worst / mean / the frame that is worst,
plus the worst frame across the whole delivery.
"""
import json
import os
import subprocess
import sys

W = '/home/user/work'
OUT = f'{W}/export/archer'
BV = '/home/user/blender_vision'
GLB = f'{OUT}/archer_final.glb'
CLIPS = [('Idle', 60), ('Walk', 48), ('Wave', 60), ('Slash', 48)]

env = dict(os.environ)
env.update({'PYTHONPATH': BV, 'BLENDER_PATH': f'{BV}/blender',
            'LD_LIBRARY_PATH': '/home/user/stublibs:/usr/local/lib/python3.11/dist-packages/bpy/lib',
            'BLENDER_USER_RESOURCES': '/tmp/bres'})

rep_all = {'file': GLB, 'bytes': os.path.getsize(GLB), 'fps': 24, 'ground_plane_z': 0.0, 'clips': {}}
for clip, n in CLIPS:
    d = f'{OUT}/audit/{clip}'
    os.makedirs(d, exist_ok=True)
    cmd = [sys.executable, f'{BV}/animation_vision.py', GLB, '--clip', clip,
           '--frames', f'1:{n}:1', '--no-render', '--ground', '0', '--output', d]
    r = subprocess.run(cmd, cwd=BV, env=env, capture_output=True, text=True, timeout=1500)
    if r.returncode:
        print('!! audit failed', clip, r.stdout[-800:], r.stderr[-800:])
        continue
    rep = json.load(open(f'{d}/animation_report.json'))
    fr = rep.get('frames') or rep.get('samples') or []
    zs = [f['model_min_z'] for f in fr if 'model_min_z' in f]
    if len(zs) != n:
        print('!! %s: tool reported %d of %d frames' % (clip, len(zs), n))
    if not zs:
        print('!! %s: no min_z in report, keys=%s' % (clip, list(rep)[:12]))
        continue
    worst_i = min(range(len(zs)), key=lambda i: zs[i])
    float_i = max(range(len(zs)), key=lambda i: zs[i])
    rep_all['clips'][clip] = {
        'frames': len(zs), 'fps': 24, 'seconds': round(len(zs) / 24.0, 2),
        'worst_min_z_cm': round(min(zs) * 100, 4), 'worst_frame': worst_i + 1,
        'max_min_z_cm': round(max(zs) * 100, 4), 'max_frame': float_i + 1,
        'mean_min_z_cm': round(sum(zs) / len(zs) * 100, 4),
        'worst_mm': round(min(zs) * 1000, 2),
    }
    print('%-6s n=%2d  worst %+.2f mm @f%-3d  mean %+.4f cm  max %+.2f mm @f%d' % (
        clip, len(zs), min(zs) * 1000, worst_i + 1, sum(zs) / len(zs) * 100, max(zs) * 1000, float_i + 1))

allw = [(c, v['worst_frame'], v['worst_mm']) for c, v in rep_all['clips'].items()]
if allw:
    w = min(allw, key=lambda t: t[2])
    rep_all['worst_overall'] = {'clip': w[0], 'frame': w[1], 'mm_below_ground': w[2],
                                'frames_measured': sum(v['frames'] for v in rep_all['clips'].values())}
    print('\nWORST OF %d FRAMES: %.2f mm below ground (%s frame %d)' % (
        rep_all['worst_overall']['frames_measured'], w[2], w[0], w[1]))
json.dump(rep_all, open(f'{OUT}/archer_grounding_audit.json', 'w'), indent=1)
print('->', f'{OUT}/archer_grounding_audit.json')
