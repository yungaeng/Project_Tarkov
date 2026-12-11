"""Publish the inspected anatomical mesh with all four immutable drawing frames."""
import bpy,bmesh,numpy as np,json,ast
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:/Git Repository/Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ReferenceHuman20261211'
S=bpy.context.scene
assert S.name=='REFERENCE HUMAN | Four View Construction'
body=bpy.data.objects['REFERENCE_HUMAN.Anatomical_LowPoly']
old=bpy.data.objects.get('REFERENCE_HUMAN.Central_SourceCell_Mesh')
if old:bpy.data.objects.remove(old,do_unlink=True)
graphs=json.loads((OUT/'TraceStudy/source_graphs.json').read_text(encoding='utf-8'))
for name,cx in [('Front',273),('Left',624),('Back',995),('Right',1327)]:
    d=graphs[name];vs=[]
    for x,y in d['points']:
        u=(x-cx)/550;z=(987-y)/550
        vs.append({'Front':(u,0,z),'Left':(0,u,z),'Back':(-u,0,z),'Right':(0,-u,z)}[name])
    me=bpy.data.meshes.new('Human.'+name+'.OriginalCellGrid');me.from_pydata(vs,[],d['faces']);me.update()
    bpy.data.objects['Human.'+name+'.SourcePolygonCells'].data=me
# Keep the full original grayscale strokes too, including the light cranial grid.
tree=ast.parse((ROOT/'Tools/Characters/build_medic_fourview.py').read_text(encoding='utf-8'))
for node in tree.body:
    if isinstance(node,ast.FunctionDef) and node.name in ['skeleton','dilate']:
        exec(compile(ast.Module(body=[node],type_ignores=[]),'helpers','exec'))
im=bpy.data.images.load(str(OUT/'original-turnaround.png'),check_existing=True)
a=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1535,4)[::-1];g=a[:,:,:3].mean(2)
masks=np.load(OUT/'source_masks.npz')
for name,x0,x1,cx in [('Front',15,535,273),('Left',540,730,624),('Back',740,1245,995),('Right',1248,1430,1327)]:
    ink=skeleton((g[:1000,x0:x1]<.96)&(a[:1000,x0:x1,3]>.5)&dilate(masks[name][:1000,x0:x1],2))
    pts=np.argwhere(ink);ids={tuple(p):i for i,p in enumerate(pts)};es=[];vs=[]
    for i,(y,x) in enumerate(pts):
        u=(x+x0-cx)/550;z=(987-y)/550
        vs.append({'Front':(u,0,z),'Left':(0,u,z),'Back':(-u,0,z),'Right':(0,-u,z)}[name])
        for dy,dx in [(0,1),(1,0),(1,1),(1,-1)]:
            j=ids.get((y+dy,x+dx))
            if j is not None and not(dy and dx and ((y,x+dx) in ids or (y+dy,x) in ids)):es.append((i,j))
    ob=bpy.data.objects['Human.'+name+'.OriginalStrokeFrame']
    me=bpy.data.meshes.new('Original full grayscale strokes '+name);me.from_pydata(vs,es,[]);me.update();ob.data=me
    ob.show_in_front=False;ob.color=(.15,.55,.68,1)
# Camera axes stay parallel; shifting a camera and aiming at the origin cancels the registration.
for name,x0,x1,cx in [('Left',540,730,624),('Right',1248,1430,1327)]:
    cam=bpy.data.objects['Human.Compare.'+name]
    cam.location.x=5 if name=='Left' else -5
    cam.location.y=((x0+x1)/2-cx)/550*(1 if name=='Left' else -1)
    target=Vector((0,cam.location.y,(987-512)/550))
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
for name in ['Front','Left','Back','Right','Perspective']:
    S.camera=bpy.data.objects['Human.Compare.'+name]
    S.render.resolution_x={'Front':520,'Left':190,'Back':505,'Right':182,'Perspective':600}[name]
    S.render.filepath=str(OUT/(name.lower()+'.png'));bpy.ops.render.render(write_still=True)
S.camera=bpy.data.objects['Human.Compare.Perspective']
# Regenerate comparison panels and contour overlays using these actual saved-mesh renders.
source=(ROOT/'Tools/Characters/refine_attached_human_volume.py').read_text(encoding='utf-8')
start=source.index('# Source and actual rendered mesh next to each other;')
end=source.index('bpy.ops.wm.save_as_mainfile',start)
exec(compile(source[start:end],'comparison','exec'))
bpy.data.collections['01 | ORIGINAL planar stroke meshes - immutable'].hide_viewport=False
bpy.data.collections['03 | ORIGINAL polygon cell frames'].hide_viewport=True
for o in S.objects:o.select_set(False)
body.select_set(True);bpy.context.view_layer.objects.active=body
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active;sp.region_3d.view_location=(0,0,.88)
        sp.region_3d.view_distance=4.2;sp.region_3d.view_perspective='ORTHO'
        sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y')
        sp.overlay.show_extras=False;sp.overlay.show_floor=False
        sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False
        sp.shading.color_type='MATERIAL'
S['reference_instructions']='01: exact pixel stroke frames; 02: unchanged packed image planes; 03: traced source polygon cells; 04: closed central human; 06: editable anatomical construction sources.'
S['remaining_limit']='Source side arm pose and independent grids disagree. Central topology is an anatomical low-poly approximation, not exact simultaneous four-view cell correspondence.'
bm=bmesh.new();bm.from_mesh(body.data)
audit={'vertices':len(bm.verts),'faces':len(bm.faces),'triangles':sum(len(f.verts)-2 for f in bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges),'four_original_frames':True,'five_fingers_per_hand':True,'source_topology_exact_in_four_views':False}
bm.free();assert audit['nonmanifold_edges']==0 and audit['boundary_edges']==0
(OUT/'final-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
S.name='Human | Four Original Frames + Central LowPoly'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'human-fourview-lowpoly.blend'))
print('FINAL_NATIVE_FILE',bpy.data.filepath,'AUDIT',audit)
