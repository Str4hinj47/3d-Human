import sys, numpy as np, bpy
CLIP = sys.argv[-1] if sys.argv[-1] in ('Idle','Walk','Wave','Slash') else 'Wave'
FRAME = int(sys.argv[-2]) if len(sys.argv) > 2 and sys.argv[-2].isdigit() else 18
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/user/work/export/archer/archer_final.glb')
ob = next(o for o in bpy.data.objects if o.type=='MESH'); me = ob.data
n = len(me.vertices)
P = np.empty(n*3); me.vertices.foreach_get('co', P); P = P.reshape(-1,3)
tri = np.fromiter((v for p in me.polygons for v in p.vertices[:3]), np.int32, count=len(me.polygons)*3).reshape(-1,3)
def edges(X):
    return np.stack([np.linalg.norm(X[tri[:,0]]-X[tri[:,1]],axis=1),
                     np.linalg.norm(X[tri[:,1]]-X[tri[:,2]],axis=1),
                     np.linalg.norm(X[tri[:,2]]-X[tri[:,0]],axis=1)],1)
rest = edges(P)
rig = next(o for o in bpy.data.objects if o.type=='ARMATURE')
act = {a.name:a for a in bpy.data.actions}[CLIP]
bpy.context.scene.frame_set(FRAME); rig.animation_data.action = act
bpy.context.scene.frame_set(FRAME)
dg = bpy.context.evaluated_depsgraph_get(); dg.update()
Q = np.empty(n*3); ob.evaluated_get(dg).data.vertices.foreach_get('co', Q); Q = Q.reshape(-1,3)
cur = edges(Q)
r = (cur/np.maximum(rest,1e-6)).max(1)
groups = list(ob.vertex_groups); cmap = {g.index:c for c,g in enumerate(groups)}
names = [g.name for g in groups]
W = np.zeros((n,len(groups)),np.float32)
for v in me.vertices:
    for g in v.groups:
        if g.group in cmap: W[v.index,cmap[g.group]] = g.weight
fin=[c for c,n in enumerate(names) if '_01.' in n or '_02.' in n]
print('clip',CLIP,'frame',FRAME,'faces >1.6x',int((r>1.6).sum()),' >3x',int((r>3).sum()),' >3x non-finger',int(((r>3)&(W[:,fin].sum(1)[tri].sum(1)<=0.01)).sum()))
cnt=0
for i in np.argsort(r)[::-1]:
    if W[tri[i]][:,fin].sum()>0.01: continue
    cnt+=1
    if cnt>15: break
    c = P[tri[i]].mean(0)
    print('f%-6d x%.2f y%.2f z%.2f  ratio %6.1f  rest %.3f posed %.3f'%(i,c[0],c[1],c[2],r[i],rest[i].max(),cur[i].max()))
    for k in tri[i]:
        b=[(names[t],round(float(W[k,t]),2)) for t in np.argsort(W[k])[::-1][:3] if W[k,t]>0]
        print('     v%-6d rest (%.2f %.2f %.2f) posed (%.2f %.2f %.2f) %s'%(k,*P[k],*Q[k],b))
