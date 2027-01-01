import bpy, addon_utils, numpy as np
addon_utils.enable("io_scene_fbx", default_set=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath="/home/user/3d-Human/google_drive/Meshy_AI_Evil_Kings_Guard_20261228_image-to-3d-texture.fbx")
o = bpy.data.objects["Mesh_0"]
me = o.data
co = np.empty(len(me.vertices)*3); me.vertices.foreach_get("co", co); co = co.reshape(-1,3)
M = np.array(o.matrix_world); P = co @ M[:3,:3].T + M[:3,3]
np.save("/home/user/work/guard_points.npy", P.astype(np.float32))
zmin, zmax = P[:,2].min(), P[:,2].max()
print(f"H={zmax-zmin:.3f} zmin={zmin:.3f} zmax={zmax:.3f}")
step = 0.06
print("z      n   clusters(x_center:xspan:ymin:ymax:count)")
z = zmin
rows=[]
while z < zmax:
    m = (P[:,2] >= z) & (P[:,2] < z+step)
    pts = P[m]
    if len(pts) > 3:
        xs = np.sort(pts[:,0]); # cluster by gaps
        clusters=[]; start=0
        for i in range(1,len(xs)):
            if xs[i]-xs[i-1] > 0.045:
                clusters.append((start,i)); start=i
        clusters.append((start,len(xs)))
        desc=[]
        for a,b in clusters:
            sub = pts[np.where(np.isin(pts[:,0], xs[a:b]))[0]] if False else pts[(pts[:,0]>=xs[a]-1e-6)&(pts[:,0]<=xs[b-1]+1e-6)]
            if len(sub) < 4: continue
            desc.append(f"{sub[:,0].mean():+.3f}:{xs[b-1]-xs[a]:.3f}:{sub[:,1].min():+.2f}/{sub[:,1].max():+.2f}:{len(sub)}")
        rows.append((z+step/2,len(pts),desc))
    z += step
for zc,n,desc in rows:
    print(f"{zc:+.2f} {n:5d}  " + " | ".join(desc))
