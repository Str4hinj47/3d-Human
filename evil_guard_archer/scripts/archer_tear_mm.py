"""Worst absolute edge growth (posed - rest) per clip: the metric that says how big a
visible tear actually is. Ratio alone is misleading on 2-3 mm seam edges."""
import bpy, json, numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/user/work/export/archer/archer_final.glb')
ob=next(o for o in bpy.data.objects if o.type=='MESH'); me=ob.data
n=len(me.vertices); P=np.empty(n*3); me.vertices.foreach_get('co',P); P=P.reshape(-1,3)
tri=np.fromiter((v for p in me.polygons for v in p.vertices[:3]),np.int32,count=len(me.polygons)*3).reshape(-1,3)
def el(X): return np.stack([np.linalg.norm(X[tri[:,0]]-X[tri[:,1]],axis=1),
                            np.linalg.norm(X[tri[:,1]]-X[tri[:,2]],axis=1),
                            np.linalg.norm(X[tri[:,2]]-X[tri[:,0]],axis=1)],1)
rest=el(P); rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
acts={a.name:a for a in bpy.data.actions}; dg=bpy.context.evaluated_depsgraph_get()
OUT = {}
for clip in ('Idle','Walk','Wave','Slash'):
    rig.animation_data.action=acts[clip]; T=int(acts[clip].frame_range[1])
    worst=0.0; wf=0; cnt_mm=0; allg=[]
    for f in range(1,T+1):
        bpy.context.scene.frame_set(f); dg.update()
        eob=ob.evaluated_get(dg); Q=np.empty(n*3); eob.data.vertices.foreach_get('co',Q)
        g=(el(Q.reshape(-1,3))-rest).max(1)
        if g.max()>worst: worst=g.max(); wf=f
        allg.append(g)
    A=np.stack(allg)
    OUT[clip]={"worst_cm":round(worst*100,1),"frame":wf,
               "faces_over_1cm":int((A.max(0)>0.01).sum()),
               "faces_over_2cm":int((A.max(0)>0.02).sum()),
               "faces_over_4cm":int((A.max(0)>0.04).sum())}
    print('%s: worst growth %.1f cm at f%d | faces ever >1 cm: %d | >2 cm: %d | >4 cm: %d'%(
        clip, worst*100, wf, OUT[clip]["faces_over_1cm"], OUT[clip]["faces_over_2cm"], OUT[clip]["faces_over_4cm"]))
json.dump({"metric":"worst absolute edge growth (posed - rest) per face, every frame, on the shipped GLB",
           "glb":"/home/user/work/export/archer/archer_final.glb",
           "note":"ratio audits are dominated by 2-3 mm seam edges; growth in cm is what a viewer sees",
           "clips":OUT}, open('/home/user/work/export/archer/archer_tear.json','w'), indent=1)
print('-> /home/user/work/export/archer/archer_tear.json')
