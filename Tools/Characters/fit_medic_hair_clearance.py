"""Bounded per-patch clearance. Move inferred depth only; never edit the body."""
import bpy,bmesh,numpy as np,json,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Hair')
body=bpy.data.objects['Medic_Bald.FourViewLowPoly'];hair=bpy.data.objects['Medic.Hair.SeparateLowPoly']
backup=bpy.data.meshes.get(hair.get('uncorrected_mesh',''))
if backup:hair.data=backup.copy()
tree=BVHTree.FromPolygons([v.co[:] for v in body.data.vertices],[p.vertices[:] for p in body.data.polygons])
bm=bmesh.new();bm.from_mesh(hair.data);bm.verts.ensure_lookup_table();pending=set(bm.verts);regions=[]
while pending:
    todo=[pending.pop()];verts=[]
    while todo:
        v=todo.pop();verts.append(v)
        for e in v.link_edges:
            w=e.other_vert(v)
            if w in pending:pending.remove(w);todo.append(w)
    c=np.mean([v.co[:] for v in verts],axis=0)
    axis=0 if abs(c[0])>abs(c[1]-.025) else 1
    sign=1 if c[axis]>(0 if axis==0 else .025) else -1
    regions.append((verts,axis,sign))
old={v:v.co.copy() for v in bm.verts}
def target(p,axis,sign):
    origin=p.copy();origin[axis]=sign*2;direction=Vector((0,0,0));direction[axis]=-sign
    hit=tree.ray_cast(origin,direction,4)[0]
    return float(hit[axis]+sign*.0025) if hit is not None else None
for iteration in range(8):
    moved=0
    for verts,axis,sign in regions:
        vset=set(verts);correction={v:0. for v in verts}
        for v in verts:
            t=target(v.co,axis,sign)
            if t is not None:correction[v]=max(0,sign*(t-v.co[axis]))
        edges={e for v in verts for e in v.link_edges}
        for e in edges:
            a,b=e.verts
            if a not in vset or b not in vset:continue
            for f in np.linspace(0,1,max(5,int(e.calc_length()/.004)+1))[1:-1]:
                p=a.co.lerp(b.co,f);t=target(p,axis,sign)
                if t is not None:
                    d=max(0,sign*(t-p[axis]));correction[a]=max(correction[a],d);correction[b]=max(correction[b],d)
        for v,d in correction.items():
            current=abs(v.co[axis]-old[v][axis]);step=min(d,max(0,.026-current))
            if step>.00001:v.co[axis]+=sign*step;moved+=1
    if not moved:break
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
report={'regions':[{'vertices':len(v),'axis':axis,'sign':sign} for v,axis,sign in regions],
        'max_depth_adjustment_mm':max((v.co-old[v]).length for v in bm.verts)*1000,
        'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges),
        'body_sha256':hashlib.sha256(np.array([v.co[:] for v in body.data.vertices],dtype=np.float64).tobytes()).hexdigest()}
bm.to_mesh(hair.data);bm.free();hair.data.update()
hair['clearance']='Bounded correction of missing depth only, measured against actual unchanged head at vertices and edge samples. No Boolean scalp cuts.'
(OUT/'scalp-clearance-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hair-03-scalp-fitted.blend'))
print('SCALP_FIT',json.dumps(report))
