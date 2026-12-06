import bpy,bmesh,json,math,ast
import numpy as np
from pathlib import Path
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Bald')
S=bpy.context.scene;ob=bpy.data.objects['Medic_Bald.FourViewLowPoly']
me=ob.data;original=np.array([v.co[:] for v in me.vertices])
# Retained front/rear polygon patches meet a narrow lateral seam. Reconcile only
# that seam's silhouette, rather than dragging entire anatomical regions.
edge_faces={}
for p in me.polygons:
    for e in p.edge_keys:edge_faces.setdefault(e,[]).append(p)
boundary=set();front=set();back=set()
for (a,b),ps in edge_faces.items():
    if len(ps)==2 and (len(ps[0].vertices)==3)!=(len(ps[1].vertices)==3):
        boundary.update((a,b))
# Identify each surface by its polygon normal before reconciling the seam.
for i in boundary:
    normal=me.vertices[i].normal
    (front if normal.y<0 else back).add(i)
for ids,others in ((front,back),(back,front)):
    if not others:continue
    choices=np.array(sorted(others));points=original[choices][:,[0,2]]
    for i in ids:
        xz=original[i,[0,2]];ds=np.linalg.norm(points-xz,axis=1);j=int(np.argmin(ds))
        if ds[j]<.018:
            # Bounded half correction keeps joint proportions and source cell interiors.
            target=xz*.65+points[j]*.35
            me.vertices[i].co.x=target[0];me.vertices[i].co.z=target[1]
me.update()
bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
pending=set(bm.verts);components=[]
while pending:
    todo=[pending.pop()];count=0
    while todo:
        v=todo.pop();count+=1
        for e in v.link_edges:
            w=e.other_vert(v)
            if w in pending:pending.remove(w);todo.append(w)
    components.append(count)
audit={'vertices':len(bm.verts),'faces':len(bm.faces),'boundary_edges':sum(e.is_boundary for e in bm.edges),
       'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'components':components,
       'max_edge_m':max(e.calc_length() for e in bm.edges),'frames_changed':False,
       'remaining':'Independent lateral drawing edge grids are not yet reproduced in the central topology.'}
bm.to_mesh(me);bm.free()
for p in me.polygons:p.use_smooth=False
# Original references remain immutable, clearly colored for comparison.
for o in S.objects:
    if 'SourceStrokeFrame' in o.name:
        o.color=(.04,.65,.85,1);o.show_in_front=True;o.hide_set(False)
    if o.name.endswith('.SourceCells'):o.hide_set(True)
    if o.type=='MESH':o.hide_render=o!=ob
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        from mathutils import Vector
        sp=area.spaces.active;sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
        sp.region_3d.view_location=(0,0,.87);sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y')
        sp.region_3d.view_distance=3.0;sp.region_3d.view_perspective='ORTHO';sp.overlay.show_extras=False
ob['status']='Low-poly human study, four orthographic silhouette checks completed; exact lateral cell correspondence still incomplete.'
ob['anatomy']='No cross-body connections, no duplicate visible body, no subdivision; source frames unchanged.'
(OUT/'final-mesh-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
# Reuse only rendering helpers and the review block, not the mesh construction.
review=(OUT.parents[4]/'Tools/Characters/review_medic_lowpoly.py').read_text(encoding='utf-8')
for node in ast.parse(review).body:
    if isinstance(node,ast.FunctionDef) and node.name=='save_image':exec(compile(ast.Module(body=[node],type_ignores=[]),'render helper','exec'))
im=next(i for i in bpy.data.images if i.packed_file and i.size[:]==(1536,1024))
source=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1];masks=np.load(str(OUT/'source_masks.npz'))
render=(OUT.parents[4]/'Tools/Characters/medic_independent_rear.py').read_text(encoding='utf-8').split('tiles=[];metrics={}')[1]
exec('tiles=[];metrics={}'+render)
print('FINAL_AUDIT',json.dumps(audit))
