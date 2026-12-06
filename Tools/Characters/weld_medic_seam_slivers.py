"""Conservative, checked collapse of near-coincident construction seams."""
import bpy,bmesh,numpy as np,json
from pathlib import Path
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Hair')
body=bpy.data.objects['Medic.Body']
if body.data.is_editmode:body.update_from_editmode()
bm=bmesh.new();bm.from_mesh(body.data);before=len(bm.verts);before_faces=len(bm.faces)
def allowed(p):return .13<p.z<1.04 and abs(p.x)<.24
edges=[e for e in bm.edges if e.calc_length()<.0045 and allowed((e.verts[0].co+e.verts[1].co)/2)]
vertices={v for e in edges for v in e.verts};patch={f for v in vertices for f in v.link_faces}
if patch:bmesh.ops.triangulate(bm,faces=list(patch),quad_method='BEAUTY',ngon_method='BEAUTY')
collapsed=0;rejected=set()
for iteration in range(120):
    candidates=[]
    for e in bm.edges:
        if e.calc_length()>.0045 or len(e.link_faces)!=2 or not all(len(f.verts)==3 for f in e.link_faces):continue
        center=(e.verts[0].co+e.verts[1].co)/2
        if not allowed(center):continue
        key=tuple(round(float(x),6) for x in center)
        if key in rejected:continue
        a,b=e.verts;na={q.other_vert(a) for q in a.link_edges};nb={q.other_vert(b) for q in b.link_edges}
        opposite={v for f in e.link_faces for v in f.verts if v not in (a,b)}
        if na&nb==opposite:candidates.append((e,key))
    if not candidates:break
    e,key=min(candidates,key=lambda item:item[0].calc_length());checkpoint=bm.copy()
    # Let the operator merge topology and coordinates together. Do not first
    # make a zero-length edge, which can remove neighbouring source polygons.
    bmesh.ops.collapse(bm,edges=[e],uvs=False)
    if any(not e.is_manifold for e in bm.edges):
        bm.free();bm=checkpoint;rejected.add(key)
    else:checkpoint.free();collapsed+=1
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
report={'before_vertices':before,'after_vertices':len(bm.verts),'before_faces':before_faces,'after_faces':len(bm.faces),
    'collapsed_sliver_edges':collapsed,'unsafe_collapses_rejected':len(rejected),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)}
if body.data.is_editmode:
    temp=bpy.data.meshes.new('Medic.SeamWeld.Commit');bm.to_mesh(temp);live=bmesh.from_edit_mesh(body.data);live.clear();live.from_mesh(temp)
    bmesh.update_edit_mesh(body.data,loop_triangles=True,destructive=True);body.update_from_editmode();bpy.data.meshes.remove(temp)
else:bm.to_mesh(body.data)
bm.free();body.data.update()
(OUT/'seam-weld-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
S=bpy.context.scene;S.camera=bpy.data.objects['Medic.Review.Perspective'];S.render.resolution_x=850;S.render.resolution_y=1000;S.render.filepath=str(OUT/'cleaned-whole.png');bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hands-cleaned.blend'))
print('SEAM_SLIVERS_CLEANED',json.dumps(report))
