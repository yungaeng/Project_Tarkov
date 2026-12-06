"""Refine only actual contact faces instead of inflating whole hair polygons."""
import bpy,bmesh,numpy as np,json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Hair')
head=bpy.data.objects['Medic.Head'];hair=bpy.data.objects['Medic.Hair']
# Preserve the live fitted mesh, including any current editor adjustments.
if bpy.context.object and bpy.context.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
checkpoint=hair.data.copy();checkpoint.name='Medic.Hair.BeforeLocalContactRetopology';checkpoint.use_fake_user=True
tree=BVHTree.FromPolygons([v.co[:] for v in head.data.vertices],[p.vertices[:] for p in head.data.polygons])
def inside(p):
    direction=Vector((.913,.371,.183)).normalized();q=p.copy();count=0
    for j in range(30):
        hit=tree.ray_cast(q,direction,4)[0]
        if hit is None:break
        count+=1;q=hit+direction*.00001
    return count%2==1
def crosses(a,b):
    d=b-a;length=d.length
    return length>.00003 and tree.ray_cast(a+d.normalized()*.00001,d.normalized(),length-.00002)[0] is not None
def outside(p):
    choices=[]
    for axis in (0,1):
        for sign in (-1,1):
            origin=p.copy();origin[axis]=sign*2;direction=Vector((0,0,0));direction[axis]=-sign
            hit=tree.ray_cast(origin,direction,4)[0]
            if hit is None:continue
            target=p.copy();target[axis]=hit[axis]+sign*.0012
            if sign*(target[axis]-p[axis])>0:choices.append(target)
    return min(choices,key=lambda p2:(p2-p).length) if choices else p
bm=bmesh.new();bm.from_mesh(hair.data);start=len(bm.verts);maxpush=0
for iteration in range(9):
    # Newly created points follow the closest physical exit, not a distant
    # extremum belonging to another view or body part.
    for v in bm.verts:
        if inside(v.co):
            target=outside(v.co);maxpush=max(maxpush,(target-v.co).length);v.co=target
    contacts=[e for e in bm.edges if crosses(e.verts[0].co,e.verts[1].co)]
    # Non-planar ngons can have a crossing only on their tessellation diagonal.
    triangulate=[]
    for f in bm.faces:
        if len(f.verts)<=3:continue
        if any(e in contacts for e in f.edges):triangulate.append(f)
    if triangulate:bmesh.ops.triangulate(bm,faces=triangulate,quad_method='BEAUTY',ngon_method='BEAUTY')
    contacts=[e for e in bm.edges if crosses(e.verts[0].co,e.verts[1].co)]
    if not contacts:break
    bmesh.ops.subdivide_edges(bm,edges=contacts,cuts=1,use_grid_fill=True,smooth=0)
for v in bm.verts:
    if inside(v.co):
        target=outside(v.co);maxpush=max(maxpush,(target-v.co).length);v.co=target
# Discard only the small ink-junction island retained in the construction file.
pending=set(bm.verts);drop=[]
while pending:
    todo=[pending.pop()];group=[]
    while todo:
        v=todo.pop();group.append(v)
        for e in v.link_edges:
            w=e.other_vert(v)
            if w in pending:pending.remove(w);todo.append(w)
    if len(group)<16:drop.extend(group)
if drop:bmesh.ops.delete(bm,geom=drop,context='VERTS')
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
report={'before_vertices':start,'after_vertices':len(bm.verts),'polygons':len(bm.faces),
    'inside_vertices':sum(inside(v.co) for v in bm.verts),
    'crossing_mesh_edges':sum(crosses(e.verts[0].co,e.verts[1].co) for e in bm.edges),
    'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges),
    'largest_local_contact_push_mm':maxpush*1000,'parts_welded':False}
bm.to_mesh(hair.data);bm.free();hair.data.update()
for p in hair.data.polygons:p.use_smooth=False
(OUT/'final-scalp-intersection-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-separated-parts.blend'))
print('LOCAL_SCALP_CONTACT_RETOPOLOGY',json.dumps(report))
