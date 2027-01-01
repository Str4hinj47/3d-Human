"""Find islands of the shipped GLB that end up floating in mid-air in a pose.

The GLB duplicates vertices at UV seams, so islands are rebuilt on welded positions.
"""
import bpy, numpy as np, sys
from mathutils import kdtree
clip = sys.argv[-2]; frame = int(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/user/work/export/archer/archer_final.glb')
ob=next(o for o in bpy.data.objects if o.type=='MESH'); me=ob.data
n=len(me.vertices); P=np.empty(n*3); me.vertices.foreach_get('co',P); P=P.reshape(-1,3)
key={}
wid=np.empty(n,np.int32)
for i,p in enumerate(P):
    k=(round(p[0],4),round(p[1],4),round(p[2],4))
    wid[i]=key.setdefault(k,len(key))
m=len(key)
parent=np.arange(m)
def find(a):
    while parent[a]!=a:
        parent[a]=parent[parent[a]]; a=parent[a]
    return a
def union(a,b):
    ra,rb=find(a),find(b)
    if ra!=rb: parent[ra]=rb
for pl in me.polygons:
    v=pl.vertices
    for j in range(1,len(v)): union(wid[v[0]],wid[v[j]])
lab={}
comp=np.array([lab.setdefault(find(i),len(lab)) for i in range(m)])
fisland=comp[wid[np.fromiter((v for p in me.polygons for v in p.vertices),np.int32)]]
# per island vertex sets (welded ids)
from collections import defaultdict
iv=defaultdict(set)
for i in range(n): iv[fisland[i]].add(wid[i])
order=sorted(iv, key=lambda k:-len(iv[k]))
cm={g.index:g.name for g in ob.vertex_groups}
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
rig.animation_data.action={a.name:a for a in bpy.data.actions}[clip]
bpy.context.scene.frame_set(frame)
dg=bpy.context.evaluated_depsgraph_get(); eob=ob.evaluated_get(dg)
Q=np.empty(n*3); eob.data.vertices.foreach_get('co',Q); Q=Q.reshape(-1,3)
rep=[i for i in range(n) if fisland[i]==order[0]]
kd=kdtree.KDTree(len(rep))
for j,i in enumerate(rep): kd.insert(Q[i],j)
kd.balance()
print('islands (welded):', [len(iv[k]) for k in order])
for k in order:
    idx=[i for i in range(n) if fisland[i]==k]
    if len(idx)>600: continue
    Pc=Q[idx].mean(0)
    d=float(min(kd.find(Q[i])[2] for i in idx))
    print('  island %5d verts posed (%.3f %.3f %.3f) nearest-main %.3f m  bind %s'%(
        len(iv[k]),Pc[0],Pc[1],Pc[2],d,[(cm[g.group],round(g.weight,2)) for g in me.vertices[idx[0]].groups]))
