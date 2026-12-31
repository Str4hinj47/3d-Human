#!/usr/bin/env python3
"""Animation extension for Blender Vision; run with Python containing bpy.

Supports exact frame/subframe capture, arbitrary camera angles, bone-weighted
regional closeups, and per-frame geometry/ground measurements. No network access.

Adapted for the fighting-game pipeline: `--angles` adds per-frame joint-angle
and end-effector measurements (knee/elbow/hip flexion, fist & toe world
positions, hips height) so combat moves can be tuned by exact numbers.
"""
import argparse, fnmatch, json, math, os, re, sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector
from PIL import Image, ImageDraw
from blender_vision import blender_harness as bv

def frames_parse(text,end,step=1):
 if text=='all':
  if step<=0:raise ValueError('--step must be positive')
  vals=[round(i*step,8) for i in range(int(math.floor(end/step))+1)]
  return vals+([end] if end-vals[-1]>1e-6 else [])
 out=[]
 for token in text.split(','):
  v=token.split(':')
  if len(v)==1:out.append(float(v[0]))
  elif len(v) in (2,3):
   start,stop=map(float,v[:2]); step=float(v[2]) if len(v)==3 else 1
   if step<=0 or stop<start:raise ValueError('Bad frame range '+token)
   out.extend([round(start+i*step,8) for i in range(int(math.floor((stop-start)/step))+1)])
  else:raise ValueError('Bad frame expression '+token)
 return out

# Joint-angle definition: angle at B measured between parent direction and bone
# direction.  Parent direction uses the parent bone's own head->tail; a couple
# of chains in this rig have the parent pointing the other way, so we instead
# measure child-head against child-tail and parent-head against child-head.
ANGLE_JOINTS = [
    ('knee.L', 'thigh.L', 'shin.L'), ('knee.R', 'thigh.R', 'shin.R'),
    ('elbow.L', 'upper_arm.L', 'forearm.L'), ('elbow.R', 'upper_arm.R', 'forearm.R'),
    ('hip.L', 'hips', 'thigh.L'), ('hip.R', 'hips', 'thigh.R'),
    ('shoulder.L', 'clavicle.L', 'upper_arm.L'), ('shoulder.R', 'clavicle.R', 'upper_arm.R'),
    ('ankle.L', 'shin.L', 'foot.L'), ('ankle.R', 'shin.R', 'foot.R'),
    ('waist', 'hips', 'spine'), ('neck', 'chest', 'neck'),
]
END_EFFECTORS = ['hips', 'hand.L', 'hand.R', 'foot.L', 'foot.R', 'toe.L', 'toe.R', 'head']

def measure_angles(arm):
    out = {}
    for label, parent, child in ANGLE_JOINTS:
        pb_p, pb_c = arm.pose.bones.get(parent), arm.pose.bones.get(child)
        if pb_p is None or pb_c is None: continue
        mw = arm.matrix_world
        a = mw @ pb_p.head
        b = mw @ pb_c.head          # joint pivot = child bone head
        c = mw @ pb_c.tail
        v1 = (b - a); v2 = (c - b)
        n1, n2 = v1.length, v2.length
        if n1 < 1e-9 or n2 < 1e-9: continue
        out[label] = round(math.degrees(v1.normalized().angle(v2.normalized())), 2)
    for name in END_EFFECTORS:
        pb = arm.pose.bones.get(name)
        if pb is None: continue
        t = arm.matrix_world @ pb.tail
        out[name] = [round(v, 4) for v in t]
    return out

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('source');p.add_argument('--clip',required=True);p.add_argument('--frames',default='all',help='e.g. 2,3.5,8:16:2 or all; frame coordinates at Blender FPS')
 p.add_argument('--step',type=float,default=1.0,help='frame sampling step when --frames all')
 p.add_argument('--views',default='right,left,front,back,iso_front,iso_back',help='named Blender Vision views or az:el, e.g. 90:5,-90:5')
 p.add_argument('--focus',default='',help='comma separated fnmatch patterns for bone/vertex groups; empty = whole mesh')
 p.add_argument('--threshold',type=float,default=.22,help='minimum summed focus-group weight')
 p.add_argument('--ground',type=float,default=None,help='world-space z of intended floor; omit to skip floor measurements')
 p.add_argument('--size',type=int,default=440);p.add_argument('--samples',type=int,default=12);p.add_argument('--output',required=True)
 p.add_argument('--rest-bounds',default='',help='Optional xmin,xmax,ymin,ymax,zmin,zmax filter in rest-pose world coordinates')
 p.add_argument('--strain',action='store_true',help='measure local edge-length strain from the rest shape')
 p.add_argument('--angles',action='store_true',help='measure per-frame joint angles and end-effector positions (fighting-game adaptation)')
 p.add_argument('--select-worst',type=int,default=0,help='pre-screen all requested frames, then render the worst N by 95th percentile strain')
 p.add_argument('--separation',type=float,default=2.0,help='minimum frame gap between selected worst samples')
 p.add_argument('--no-render',action='store_true');p.add_argument('--ortho',action='store_true');p.add_argument('--scene-fps',type=int,default=24)
 args=p.parse_args();out=Path(args.output).resolve();out.mkdir(exist_ok=True,parents=True)
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.scene.render.fps=args.scene_fps
 bpy.ops.import_scene.gltf(filepath=str(Path(args.source).resolve()))
 scene=bpy.context.scene
 arm=next(o for o in scene.objects if o.type=='ARMATURE');mesh=max((o for o in scene.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
 for t in arm.animation_data.nla_tracks:t.mute=True
 if args.clip not in bpy.data.actions:raise ValueError('Clip not found; available: '+', '.join(a.name for a in bpy.data.actions))
 act=bpy.data.actions[args.clip];arm.animation_data.action=act;last=float(act.frame_range[1]);frames=frames_parse(args.frames,last,args.step)
 if any(f < 0 or f>last+1e-5 for f in frames):raise ValueError(f'frames must lie in [0,{last}]')
 patterns=[x.strip() for x in args.focus.split(',') if x.strip()];match=[g for g in mesh.vertex_groups if any(fnmatch.fnmatchcase(g.name,s) for s in patterns)];mids=set(g.index for g in match)
 if patterns and not match:raise ValueError('No vertex groups match '+args.focus)
 inds=np.arange(len(mesh.data.vertices),dtype=np.int32)
 if patterns:
  inds=np.array([v.index for v in mesh.data.vertices if sum(x.weight for x in v.groups if x.group in mids)>=args.threshold],dtype=np.int32)
  if len(inds)<3:raise ValueError('Focus matched fewer than 3 vertices')
 # Optional ROI defined in the undeformed model's rest coordinates, independent of camera.
 rest=np.empty(len(mesh.data.vertices)*3,np.float32);mesh.data.vertices.foreach_get('co',rest);rest=rest.reshape(-1,3);R=np.array(mesh.matrix_world);rest=rest@R[:3,:3].T+R[:3,3]
 if args.rest_bounds:
  bounds=[float(z) for z in args.rest_bounds.split(',')]
  if len(bounds)!=6:raise ValueError('--rest-bounds requires six comma-separated numbers')
  keep=np.ones(len(rest),dtype=bool)
  for axis in range(3):keep &= (rest[:,axis]>=bounds[2*axis])&(rest[:,axis]<=bounds[2*axis+1])
  inds=inds[keep[inds]]
  if len(inds)<3:raise ValueError('rest bounds matched fewer than 3 vertices')
 edge_ids=None;edge_lengths=None
 if args.strain:
  edges=np.empty(len(mesh.data.edges)*2,np.int32);mesh.data.edges.foreach_get('vertices',edges);edges=edges.reshape(-1,2);keep=np.zeros(len(rest),dtype=bool);keep[inds]=True;edge_ids=edges[keep[edges[:,0]]&keep[edges[:,1]]];edge_lengths=np.linalg.norm(rest[edge_ids[:,0]]-rest[edge_ids[:,1]],axis=1);valid=edge_lengths>1e-6;edge_ids=edge_ids[valid];edge_lengths=edge_lengths[valid]
  if not len(edge_ids):raise ValueError('No nonzero rest edges inside selection')
 if args.select_worst and not args.strain:raise ValueError('--select-worst requires --strain')
 dg=bpy.context.evaluated_depsgraph_get()
 def evaluate(frame):
  scene.frame_set(int(math.floor(frame)),subframe=frame-math.floor(frame));ev=mesh.evaluated_get(dg);m=ev.to_mesh();co=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',co);co=co.reshape(-1,3);M=np.array(ev.matrix_world);world=co@M[:3,:3].T+M[:3,3];ev.to_mesh_clear();return world
 def strain(world):
  lengths=np.linalg.norm(world[edge_ids[:,0]]-world[edge_ids[:,1]],axis=1);err=np.abs(lengths/edge_lengths-1);return {'edge_count':len(err),'mean':float(np.mean(err)),'p95':float(np.quantile(err,.95)),'max':float(np.max(err))}
 ranking=[]
 if args.select_worst:
  ranking=sorted([{'frame':f,**strain(evaluate(f))} for f in frames],key=lambda x:x['p95'],reverse=True)
  selected=[]
  for entry in ranking:
   if all(abs(entry['frame']-f)>=args.separation for f in selected):selected.append(entry['frame'])
   if len(selected)>=args.select_worst:break
  frames=sorted(selected)
  print('AUTOSELECTED',frames,flush=True)
 specs=[bv._parse_view_spec(s.strip()) for s in args.views.split(',') if s.strip()]
 if not args.no_render:
  bv._configure_render_engine(scene,{'width':args.size,'height':args.size,'samples':args.samples,'denoise':False,'threads':2,'background':'dark'});scene.cycles.max_bounces=3
  bv._setup_studio_world(scene,'dark');bv._setup_studio_lights(scene,Vector((0,0,.9)),1.8,'dark')
  cam_data=bpy.data.cameras.new('BV_AnimationCamera');cam=bpy.data.objects.new('BV_AnimationCamera',cam_data);scene.collection.objects.link(cam);scene.camera=cam
 results=[];images=[]
 for frame in frames:
  world=evaluate(frame);roi=world[inds];lo=roi.min(0);hi=roi.max(0);ctr=(lo+hi)/2
  item={'frame':frame,'time_sec':round(frame/args.scene_fps,6),'bbox_min':lo.tolist(),'bbox_max':hi.tolist(),'model_min_z':float(world[:,2].min()),'focus_min_z':float(lo[2]),'views':[]}
  if args.ground is not None:item.update({'ground_z':args.ground,'focus_ground_clearance':float(lo[2]-args.ground),'model_ground_clearance':float(world[:,2].min()-args.ground)})
  if args.strain:item['surface_strain']=strain(world)
  if args.angles:item['angles']=measure_angles(arm)
  if not args.no_render:
   points=[Vector((x,y,z)) for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])]
   for spec in specs:
    camera=bv._position_camera_tight(cam,Vector(ctr),points,float(spec['az']),float(spec['el']),1,args.ortho or bool(spec.get('ortho_eligible')),52,.79,1)
    label=re.sub(r'[^A-Za-z0-9_-]','_',spec['name']);filename=f"f{frame:08.3f}_{label}.png";path=out/filename;scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
    item['views'].append({'name':spec['name'],'azimuth':spec['az'],'elevation':spec['el'],'image':filename,'camera':camera});images.append((path,frame,spec['name']))
  results.append(item)
  print('AUDITED',args.clip,frame,flush=True)
 report={'source':str(Path(args.source).resolve()),'clip':args.clip,'frame_range':[0,last],'fps':args.scene_fps,'focus':args.focus,'matched_groups':[g.name for g in match],'vertex_count':int(len(inds)),'views_requested':args.views,'ground':args.ground,'rest_bounds':args.rest_bounds,'angles_joints':args.angles,'strain_ranking':ranking,'samples':results}
 (out/'animation_report.json').write_text(json.dumps(report,indent=2))
 if images:
  cols=min(len(specs),4);rows=math.ceil(len(images)/cols);size=args.size;thumb=min(size,400);sheet=Image.new('RGB',(cols*thumb,rows*(thumb+26)),'#171e26');draw=ImageDraw.Draw(sheet)
  for i,(path,frame,name) in enumerate(images):
   x=(i%cols)*thumb;y=(i//cols)*(thumb+26);im=Image.open(path).convert('RGB').resize((thumb,thumb));sheet.paste(im,(x,y+26));draw.text((x+7,y+7),f'{args.clip} frame {frame:g} | {name}',fill='white')
  sheet.save(out/'contact_sheet.jpg',quality=92)
 print('REPORT',out/'animation_report.json',flush=True)
if __name__=='__main__':main()
