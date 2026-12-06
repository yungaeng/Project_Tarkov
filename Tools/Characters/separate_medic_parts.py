"""Separate head, body and hair, preserving their fitted assembly placement."""
import bpy,bmesh,numpy as np,json,hashlib
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:\Git Repository\Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Hair'
S=bpy.context.scene;source=bpy.data.objects['Medic_Bald.FourViewLowPoly']
hair=bpy.data.objects.get('Medic.Hair') or bpy.data.objects['Medic.Hair.SeparateLowPoly']
hair.name='Medic.Hair'
parts=bpy.data.collections.get('MEDIC_Final_Separate_Parts')
if not parts:parts=bpy.data.collections.new('MEDIC_Final_Separate_Parts');S.collection.children.link(parts)
for c in list(hair.users_collection):c.objects.unlink(hair)
parts.objects.link(hair)
# Remove the tiny residual ink-junction island, retaining the four actual hair patches.
bm=bmesh.new();bm.from_mesh(hair.data);pending=set(bm.verts);groups=[]
while pending:
    todo=[pending.pop()];group=[]
    while todo:
        v=todo.pop();group.append(v)
        for e in v.link_edges:
            w=e.other_vert(v)
            if w in pending:pending.remove(w);todo.append(w)
    groups.append(group)
drop=[v for g in groups if len(g)<16 for v in g]
if drop:bmesh.ops.delete(bm,geom=drop,context='VERTS')
bm.to_mesh(hair.data);bm.free()
neck_z=1.455
for name,upper in [('Medic.Head',True),('Medic.Body',False)]:
    old=bpy.data.objects.get(name)
    if old:bpy.data.objects.remove(old,do_unlink=True)
    ob=source.copy();ob.data=source.data.copy();ob.name=name;parts.objects.link(ob)
    bm=bmesh.new();bm.from_mesh(ob.data)
    result=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.000001,
        plane_co=(0,0,neck_z),plane_no=(0,0,1),clear_inner=upper,clear_outer=not upper)
    edges=[e for e in bm.edges if e.is_boundary and all(abs(v.co.z-neck_z)<.00001 for v in e.verts)]
    if edges:bmesh.ops.holes_fill(bm,edges=edges,sides=0)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(ob.data);bm.free()
    ob.hide_render=False;ob.hide_set(False);ob.show_wire=True;ob.show_all_edges=True
    ob['part']='Independent head with upper neck' if upper else 'Independent body with lower neck'
    ob['neck_joint_height_m']=neck_z;ob['not_welded']=True
    for p in ob.data.polygons:p.use_smooth=False
    print('SEPARATED',name,len(ob.data.vertices),len(ob.data.polygons),[min(v.co.z for v in ob.data.vertices),max(v.co.z for v in ob.data.vertices)])
archive=bpy.data.collections.get('MEDIC_Archive_WholeBody_Before_PartSplit')
if not archive:archive=bpy.data.collections.new('MEDIC_Archive_WholeBody_Before_PartSplit');S.collection.children.link(archive)
for c in list(source.users_collection):c.objects.unlink(source)
archive.objects.link(source);archive.hide_render=True;archive.hide_viewport=True;source.hide_render=True;source.hide_set(True)
for o in S.objects:
    if o.type=='MESH':o.hide_render=o.name not in ['Medic.Head','Medic.Body','Medic.Hair']
    if '.OriginalInk' in o.name:
        o.location={'Front':(0,-.65,0),'Back':(0,.65,0),'Left':(.65,0,0),'Right':(-.65,0,0)}[o.name.split('.')[2]]
        o.show_in_front=True
for o in S.objects:o.select_set(False)
for name in ['Medic.Head','Medic.Body','Medic.Hair']:bpy.data.objects[name].hide_set(False)
bpy.data.objects['Medic.Body'].select_set(True);bpy.context.view_layer.objects.active=bpy.data.objects['Medic.Body']
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active;sp.region_3d.view_location=(0,0,.88);sp.region_3d.view_distance=3
        sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y');sp.region_3d.view_perspective='ORTHO'
        sp.shading.type='SOLID';sp.shading.color_type='MATERIAL';sp.overlay.show_extras=False
S.camera=bpy.data.objects['Medic.Review.Perspective'];S.render.resolution_x=850;S.render.resolution_y=1000
S['assembly']='Three independent mesh objects: Medic.Head, Medic.Body, Medic.Hair. Fitted in place, not joined or welded.'
report={'parts':{},'neck_plane_z_m':neck_z,'head_body_welded':False,'hair_joined_to_body':False,'removed_hair_ink_fragment_vertices':len(drop)}
for name in ['Medic.Head','Medic.Body','Medic.Hair']:
    ob=bpy.data.objects[name];bm=bmesh.new();bm.from_mesh(ob.data);ob.data.calc_loop_triangles()
    report['parts'][name]={'vertices':len(bm.verts),'polygons':len(bm.faces),'triangles':len(ob.data.loop_triangles),
        'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)}
    bm.free()
(OUT/'separate-parts-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
# Standalone hair presentation, with the body/head kept hidden for recoverable context.
for name in ['Medic.Head','Medic.Body']:
    bpy.data.objects[name].hide_render=True;bpy.data.objects[name].hide_set(True)
S.camera=bpy.data.objects['Medic.Hair.Review.ThreeQuarter']
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hair-separate.blend'))
for name in ['Medic.Head','Medic.Body']:
    bpy.data.objects[name].hide_render=False;bpy.data.objects[name].hide_set(False)
S.camera=bpy.data.objects['Medic.Review.Perspective']
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-separated-parts.blend'))
print('SEPARATE_PARTS_AUDIT',json.dumps(report))
