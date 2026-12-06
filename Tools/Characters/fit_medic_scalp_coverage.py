"""Conformal hair underlining, below the edited exterior instead of crossing it."""
import bpy,bmesh,numpy as np,math,json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Hair')
hair=bpy.data.objects['Medic.Hair'];head=bpy.data.objects['Medic.Head']
if hair.data.is_editmode:hair.update_from_editmode()
hair_backup=hair.data.copy();hair_backup.name='Medic.Hair.BeforeConformalScalpLining';hair_backup.use_fake_user=True
A=np.load(str(OUT/'source-alpha.npz'))['alpha'];front=A[:,20:558]
p=np.pad(front,1);boundary=front&~(p[:-2,1:-1]&p[2:,1:-1]&p[1:-1,:-2]&p[1:-1,2:]);by,bx=np.where(boundary);boundary_points=np.column_stack([bx+20,by]).astype(float)
def scalar(pos):
    px=296+pos.x*1700;py=3089.45-pos.z*1700
    xy=np.array([px,py]);distance=math.sqrt(float(np.min(np.sum((boundary_points-xy)**2,axis=1))))
    ix=int(np.clip(round(px),0,2171));iy=int(np.clip(round(py),0,723));return (distance if A[iy,ix] else -distance)+2.
head.data.calc_loop_triangles()
tree=BVHTree.FromPolygons([v.co[:] for v in head.data.vertices],[t.vertices[:] for t in head.data.loop_triangles],all_triangles=True)
cache={}
def coverage(q):
    key=tuple(round(float(x),7) for x in q)
    if key not in cache:
        hit=tree.ray_cast(Vector((q.x,-2,q.z)),Vector((0,1,0)),4)[0]
        visible=hit is not None and abs(hit.y-q.y)<.0025
        cache[key]=scalar(q) if visible else 200.
    return cache[key]
# Resolve the hairline on the actual rendered skin triangles, so a large head
# polygon cannot interpolate across a small fringe/temple opening.
refined=bmesh.new();hv=[refined.verts.new(v.co) for v in head.data.vertices]
for tri in head.data.loop_triangles:refined.faces.new([hv[i] for i in tri.vertices])
for _ in range(3):
    selected=[]
    for f in refined.faces:
        values=[coverage(v.co) for v in f.verts];mid=coverage(f.calc_center_median())
        if min(values+[mid])<25 and max(values+[mid])> -25 and max(v.co.z for v in f.verts)>1.51:selected.append(f)
    edges={e for f in selected for e in f.edges}
    if edges:bmesh.ops.subdivide_edges(refined,edges=list(edges),cuts=1,use_grid_fill=True,smooth=0)
    ngons=[f for f in refined.faces if len(f.verts)>3]
    if ngons:bmesh.ops.triangulate(refined,faces=ngons,quad_method='BEAUTY',ngon_method='BEAUTY')
refined.verts.ensure_lookup_table();refined.verts.index_update()
nodes=[(v.co.copy(),coverage(v.co)) for v in refined.verts]
source_faces=[[v.index for v in f.verts] for f in refined.faces];refined.free()
points=[];faces=[];lookup={}
def index(p):
    key=tuple(round(float(x),7) for x in p)
    if key not in lookup:lookup[key]=len(points);points.append(p.copy())
    return lookup[key]
def clip(poly,kind):
    result=[]
    for p,q in zip(poly,poly[1:]+poly[:1]):
        a=p[0].z-1.51 if kind=='height' else p[1];b=q[0].z-1.51 if kind=='height' else q[1]
        if a>=0:result.append(p)
        if (a>=0)!=(b>=0):
            t=a/(a-b);result.append((p[0].lerp(q[0],t),p[1]*(1-t)+q[1]*t))
    return result
for f in source_faces:
    poly=clip([nodes[i] for i in f],'height')
    if len(poly)>2:poly=clip(poly,'hairline')
    ids=list(dict.fromkeys(index(p[0]) for p in poly))
    if len(ids)>2:faces.append(ids)
surface=bmesh.new();vv=[surface.verts.new(p) for p in points]
for f in faces:
    try:surface.faces.new([vv[i] for i in f])
    except ValueError:pass
surface.verts.ensure_lookup_table();surface.verts.index_update()
faces=[[v.index for v in f.verts] for f in surface.faces];bounds=[(e.verts[0].index,e.verts[1].index) for e in surface.edges if e.is_boundary];surface.free()
outer=[];inner=[]
for p in points:
    normal=Vector((p.x,p.y-.025,(p.z-1.64)*.8)).normalized()
    outer.append(p+normal*.0012);inner.append(p-normal*.0002)
bm=bmesh.new();bm.from_mesh(hair.data)
tag=bm.verts.layers.int.get('continuous_hair_base') or bm.verts.layers.int.new('continuous_hair_base')
oldbase=[v for v in bm.verts if v[tag] in (1,2)]
if oldbase:bmesh.ops.delete(bm,geom=oldbase,context='VERTS')
edited_count=len(bm.verts);new=[bm.verts.new(p) for p in outer+inner];n=len(outer)
for v in new:v[tag]=1
for f in faces:bm.faces.new([new[i] for i in f]);bm.faces.new([new[i+n] for i in reversed(f)])
for a,b in bounds:bm.faces.new([new[a],new[b],new[b+n],new[a+n]])
# Reuse the successful small crown closure; it stays safely beneath the exterior.
source=bpy.data.meshes.get('Medic.Hair.BeforeContinuousInnerBase');group=hair.vertex_groups['Cleanup.CrownInnerClosure']
selected={v.index for v in source.vertices if any(g.group==group.index and g.weight>.5 for g in v.groups)}
crown={i:bm.verts.new(source.vertices[i].co) for i in selected}
for v in crown.values():v[tag]=2
for f in source.polygons:
    if all(i in selected for i in f.vertices):bm.faces.new([crown[i] for i in f.vertices])
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
report={'manual_outer_hair_vertices_preserved':edited_count,'conformal_lining_vertices':len(new),'crown_lining_vertices':len(crown),
    'body_and_face_not_modified':True,'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),
    'zero_area_faces':sum(f.calc_area()<1e-10 for f in bm.faces)}
if report['boundary_edges'] or report['nonmanifold_edges']:bm.free();raise RuntimeError('Conformal lining needs a closed boundary.')
if hair.data.is_editmode:
    temp=bpy.data.meshes.new('Medic.ConformalLining.Commit');bm.to_mesh(temp);live=bmesh.from_edit_mesh(hair.data);live.clear();live.from_mesh(temp);bmesh.update_edit_mesh(hair.data,loop_triangles=True,destructive=True);hair.update_from_editmode();bpy.data.meshes.remove(temp)
else:bm.to_mesh(hair.data)
bm.free();hair.data.update()
hair['scalp_coverage']='Conformal dark underlining follows the actual head below the original edited hair, with the original reference face opening retained; crown closure stays internal.'
(OUT/'conformal-scalp-coverage-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
S=bpy.context.scene
for label,cam in [('head','Medic.Hair.Review.ThreeQuarter'),('head-front','Medic.Hair.Review.Front'),('head-top','Medic.Hair.Review.Top'),('head-left','Medic.Hair.Review.Left'),('head-right','Medic.Hair.Review.Right')]:
    S.camera=bpy.data.objects[cam];S.render.resolution_x=900;S.render.resolution_y=900;S.render.filepath=str(OUT/('cleaned-'+label+'.png'));bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hands-cleaned.blend'))
print('CONFORMAL_SCALP_COVERAGE',json.dumps(report))
