import bpy, bmesh, sys, os
path=os.environ.get('BLEND_IN','/home/user/work/archer_rigged_boneheat.blend')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=path)
me=bpy.data.objects['Archer'].data
bm=bmesh.new(); bm.from_mesh(me); bm.edges.ensure_lookup_table()
op=[e for e in bm.edges if len(e.link_faces)==1]
print(path,'faces',len(bm.faces),'open edges',len(op))
