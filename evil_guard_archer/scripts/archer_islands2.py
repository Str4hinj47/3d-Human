import bpy, bmesh, numpy as np, sys, os
path = os.environ.get('BLEND_IN', '/home/user/work/archer_rigged.blend')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=path)
ob=bpy.data.objects['Archer']; me=ob.data
bm=bmesh.new(); bm.from_mesh(me)
seen=set(); comps=[]
for f in bm.faces:
    if f in seen: continue
    q=[f]; seen.add(f); comp=[]
    while q:
        g=q.pop(); comp.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h not in seen: seen.add(h); q.append(h)
    pts=np.array([[v.co.x,v.co.y,v.co.z] for g in comp for v in g.verts])
    comps.append((len(comp), pts.mean(0), pts.min(0), pts.max(0)))
comps.sort(key=lambda c:c[0], reverse=True)
print(path, 'islands:', len(comps))
for n,c,lo,hi in comps:
    print('  %6d faces centre (%.3f %.3f %.3f)  x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f'%(
        n,c[0],c[1],c[2],lo[0],hi[0],lo[1],hi[1],lo[2],hi[2]))
