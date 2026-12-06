"""Continuous reference-shaped inner bob lining: preserve the edited exterior.
Face opening follows the original front alpha; scalp coverage is continuous.
"""
import bpy,bmesh,numpy as np,math,json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Hair')
hair=bpy.data.objects['Medic.Hair'];head=bpy.data.objects['Medic.Head']
if hair.data.is_editmode:hair.update_from_editmode()
backup=hair.data.copy();backup.name='Medic.Hair.BeforeContinuousInnerBase';backup.use_fake_user=True
A=np.load(str(OUT/'source-alpha.npz'))['alpha'];data=json.loads((OUT/'original-hair-cell-graphs.json').read_text(encoding='utf-8'))
pad=np.pad(A,6);dilated=np.logical_or.reduce([pad[y:y+A.shape[0],x:x+A.shape[1]] for y in range(13) for x in range(13)])
def envelope(name,py):
    x0,_,x1,_=data[name]['crop'];yy=int(np.clip(round(py),0,723));xs=np.flatnonzero(A[yy,x0:x1])+x0
    if not len(xs):
        for dy in [1,-1,2,-2,4,-4,8,-8]:
            yy2=int(np.clip(yy+dy,0,723));xs=np.flatnonzero(A[yy2,x0:x1])+x0
            if len(xs):break
    return (float(xs[0]),float(xs[-1])) if len(xs) else (data[name]['cx']-2,data[name]['cx']+2)
tree=BVHTree.FromPolygons([v.co[:] for v in head.data.vertices],[p.vertices[:] for p in head.data.polygons])
N=32;rows=[85,100,120,145,170,195,225,260,300,340,380,420,460,500,535];points=[]
for py in rows:
    f=envelope('Front',py);b=envelope('Back',py);l=envelope('Left',py);r=envelope('Right',py)
    rx=max(.003,((f[1]-f[0])+(b[1]-b[0]))/6800)*.965
    front=((l[0]-790)+(1930-r[1]))/3400;back=((l[1]-790)+(1930-r[0]))/3400;cy=(front+back)/2;ry=max(.003,(back-front)/2)*.965
    z=(3089.45-py)/1700
    for j in range(N):
        t=2*math.pi*j/N;p=Vector((rx*math.cos(t),cy+ry*math.sin(t),z))
        radial=Vector((math.cos(t),math.sin(t),0));origin=p+radial*.45
        hit=tree.ray_cast(origin,-radial,.9)[0]
        if hit is not None:
            skin=(hit-p).dot(radial)
            if skin>-.003:p+=radial*(skin+.003)
        points.append(p)
faces=[]
for i in range(len(rows)-1):
    for j in range(N):
        ids=[i*N+j,(i+1)*N+j,(i+1)*N+(j+1)%N,i*N+(j+1)%N]
        p=sum((points[k] for k in ids),Vector())/4;py=3089.45-p.z*1700
        # The original face opening remains open; the rear and side scalp do not.
        if math.sin(2*math.pi*(j+.5)/N)<-.05:
            px=int(round(296+p.x*1700));yy=int(np.clip(round(py),0,723))
            if not(0<=px<2172 and dilated[yy,px]):continue
        faces.append(ids)
top=bm_top=None
top_index=len(points);points.append(Vector((0,.015,1.7682)))
for j in range(N):faces.append([top_index,j,(j+1)%N])
surface=bmesh.new();sv=[surface.verts.new(p) for p in points]
for ids in faces:surface.faces.new([sv[k] for k in ids])
loose=[v for v in surface.verts if not v.link_faces]
if loose:bmesh.ops.delete(surface,geom=loose,context='VERTS')
surface.normal_update()
# Ensure outward vertex normals before applying a bounded inward thickness.
score=0
for f in surface.faces:
    c=f.calc_center_median();score+=f.normal.dot(Vector((c.x,c.y-.025,0)))
if score<0:
    for f in surface.faces:f.normal_flip()
surface.normal_update();surface.verts.ensure_lookup_table();surface.verts.index_update()
outer=[v.co.copy() for v in surface.verts];inner=[v.co-v.normal*.0014 for v in surface.verts]
sf=[[v.index for v in f.verts] for f in surface.faces];bound=[(e.verts[0].index,e.verts[1].index) for e in surface.edges if e.is_boundary];surface.free()
bm=bmesh.new();bm.from_mesh(hair.data);bm.verts.ensure_lookup_table();old_count=len(bm.verts)
# Replace only the earlier small automatic crown insert, not the edited strands.
group=hair.vertex_groups.get('Cleanup.CrownInnerClosure')
if group:
    selected=[]
    for v in hair.data.vertices:
        if any(g.group==group.index and g.weight>.5 for g in v.groups):selected.append(bm.verts[v.index])
    if selected:bmesh.ops.delete(bm,geom=selected,context='VERTS')
existing=[v.co.copy() for v in bm.verts];n=len(outer)
tag=bm.verts.layers.int.get('continuous_hair_base') or bm.verts.layers.int.new('continuous_hair_base')
vs=[bm.verts.new(p) for p in outer+inner]
newfaces=[]
for ids in sf:
    newfaces.append(bm.faces.new([vs[k] for k in ids]));newfaces.append(bm.faces.new([vs[k+n] for k in reversed(ids)]))
for a,b in bound:newfaces.append(bm.faces.new([vs[a],vs[b],vs[b+n],vs[a+n]]))
for v in vs:v[tag]=1
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
report={'existing_edited_hair_vertices':len(existing),'inner_base_vertices':len(vs),'inner_base_faces':len(newfaces),
    'manual_exterior_coordinates_changed':False,'face_opening_from_original_alpha':True,
    'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)}
if report['boundary_edges'] or report['nonmanifold_edges']:bm.free();raise RuntimeError('Inner lining must remain watertight.')
if hair.data.is_editmode:
    temp=bpy.data.meshes.new('Medic.InnerBase.Commit');bm.to_mesh(temp);live=bmesh.from_edit_mesh(hair.data);live.clear();live.from_mesh(temp);bmesh.update_edit_mesh(hair.data,loop_triangles=True,destructive=True);hair.update_from_editmode();bpy.data.meshes.remove(temp)
else:bm.to_mesh(hair.data)
bm.free();hair.data.update()
hair['scalp_coverage']='Continuous inner bob shell follows four original silhouette envelopes, retains original front face opening, covers visible scalp between edited strands.'
(OUT/'continuous-hair-base-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
S=bpy.context.scene
for label,camera in [('head','Medic.Hair.Review.ThreeQuarter'),('head-front','Medic.Hair.Review.Front'),('head-top','Medic.Hair.Review.Top')]:
    S.camera=bpy.data.objects[camera];S.render.resolution_x=900;S.render.resolution_y=900;S.render.filepath=str(OUT/('cleaned-'+label+'.png'));bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hands-cleaned.blend'))
print('CONTINUOUS_SCALP_COVERAGE',json.dumps(report))
