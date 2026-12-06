"""Low-poly source-cell shell with immutable original-pixel construction guides."""
import bpy,bmesh,ast,json,math,hashlib
import numpy as np
from pathlib import Path
from collections import deque
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
ROOT=Path(r'F:\Git Repository\Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Bald'
S=bpy.context.scene
# Reuse the repository's cell tracing and constrained planar graph routines.
for filename,names in [('trace_turnaround_cells.py',['hull']),('assemble_traced_five.py',['graph','rdp','complete_graph'])]:
    tree=ast.parse((ROOT/'Tools/Characters'/filename).read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node,ast.FunctionDef) and node.name in names:
            exec(compile(ast.Module(body=[node],type_ignores=[]),filename,'exec'))
SOURCE=ROOT/'docs/img/새 폴더/04_medic_bald_v2.png'
im=next(i for i in bpy.data.images if i.packed_file and i.size[:]==(1536,1024))
rgba=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1]
gray=rgba[:,:,:3].mean(2);white=gray>.84
VIEWS=[('Front',50,505,279,(0,-.65,0)),('Left',515,685,600,(-.65,0,0)),('Back',740,1210,976,(0,.65,0)),('Right',1220,1390,1305,(.65,0,0))]
col=bpy.data.collections.get('06_ORIGINAL_Polygon_Cells') or bpy.data.collections.new('06_ORIGINAL_Polygon_Cells')
if col.name not in S.collection.children:S.collection.children.link(col)
graphs={};records={};masks=np.load(str(OUT/'source_masks.npz'))
for name,x0,x1,cx,loc in VIEWS:
    m=white[20:996,x0:x1].copy();cells=[]
    for yy in range(m.shape[0]):
        for xx in range(m.shape[1]):
            if not m[yy,xx]:continue
            m[yy,xx]=False;todo=[(yy,xx)];edge=[];count=0
            while todo:
                y,x=todo.pop();count+=1;is_edge=False
                for dy,dx in ((0,1),(1,0),(0,-1),(-1,0)):
                    ny,nx=y+dy,x+dx
                    if not(0<=ny<m.shape[0] and 0<=nx<m.shape[1]):is_edge=True;continue
                    if m[ny,nx]:m[ny,nx]=False;todo.append((ny,nx))
                    elif not white[ny+20,nx+x0]:is_edge=True
                if is_edge:edge.append((x+x0,y+20))
            if 14<count<12000:
                p=hull(edge)
                if len(p)>2:cells.append({'corners':p,'area_px':count})
    pp,ff=graph(cells)
    mask=np.zeros((1024,1536),dtype=bool);mask[20:996,x0:x1]=masks[name]
    pp,ff=complete_graph(pp,ff,mask,x0,x1,20)
    graphs[name]=(pp,ff)
    vs=[]
    for x,y in pp:
        u=(x-cx)/550;z=(987-y)/550
        vs.append({'Front':(u,0,z),'Left':(0,u,z),'Back':(-u,0,z),'Right':(0,-u,z)}[name])
    me=bpy.data.meshes.new('Medic.'+name+'.SourceCells');me.from_pydata(vs,[],ff);me.update()
    ob=bpy.data.objects.new(me.name,me);col.objects.link(ob);ob.location=loc
    ob.display_type='WIRE';ob.show_in_front=True;ob.hide_render=True;ob.hide_select=True
    ob['source']='Original image cells, in original source coordinates. No fit, rescale, or warp.'
    ob['sha256']=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    ob.lock_location=(True,)*3;ob.lock_rotation=(True,)*3;ob.lock_scale=(True,)*3
    records[name]={'cells':len(cells),'vertices':len(pp),'faces':len(ff)}
    # Exact unwarped original UV image mesh. This preserves curved strokes and shading too.
    pix=[(x0,996),(x1,996),(x1,20),(x0,20)]
    iv=[]
    for x,y in pix:
        u=(x-cx)/550;z=(987-y)/550
        iv.append({'Front':(u,0,z),'Left':(0,u,z),'Back':(-u,0,z),'Right':(0,-u,z)}[name])
    me2=bpy.data.meshes.new('Medic.'+name+'.OriginalImagePlane');me2.from_pydata(iv,[],[(0,1,2,3)]);me2.update()
    uv=me2.uv_layers.new(name='Original_Pixels')
    for loop,(x,y) in zip(me2.loops,pix):uv.data[loop.index].uv=(x/1536,1-y/1024)
    mat=bpy.data.materials.new('Original PNG '+name);mat.use_nodes=True
    nt=mat.node_tree;nt.nodes.clear();tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im
    em=nt.nodes.new('ShaderNodeEmission');nt.links.new(tex.outputs['Color'],em.inputs['Color'])
    out=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(em.outputs[0],out.inputs['Surface']);me2.materials.append(mat)
    ip=bpy.data.objects.new(me2.name,me2);col.objects.link(ip);ip.location=loc;ip.hide_render=True;ip.hide_set(True)
    ip.hide_select=True;ip['source_sha256']=ob['sha256'];ip['unwarped']=True
# The first loft's Boolean union proved unsuitable for disconnected finger/ear junctions.
# Use intact construction surfaces only as depth samples, without carrying their topology.
vs=[];fs=[]
for ob in bpy.data.collections['03_CONSTRUCTION_Editable_Lofts'].objects:
    off=len(vs);vs.extend(v.co.copy() for v in ob.data.vertices)
    fs.extend(tuple(off+i for i in p.vertices) for p in ob.data.polygons)
bvh=BVHTree.FromPolygons(vs,fs,all_triangles=False)
pp,ff=graphs['Front'];n=len(pp);front=[];back=[]
missing=0
for px,py in pp:
    x,z=(px-279)/550,(987-py)/550
    a=bvh.ray_cast(Vector((x,-2,z)),Vector((0,1,0)),4)[0]
    b=bvh.ray_cast(Vector((x,2,z)),Vector((0,-1,0)),4)[0]
    if a is None or b is None:
        near=bvh.find_nearest(Vector((x,0,z)))[0]
        cy=near.y if near is not None else 0
        yf,yb=cy-.003,cy+.003;missing+=1
    else:yf,yb=a.y,b.y
    front.append((x,yf,z));back.append((x,yb,z))
vertices=front+back
faces=[list(f) for f in ff]+[[i+n for i in reversed(f)] for f in ff]
ec={}
for f in ff:
    for a,b in zip(f,f[1:]+f[:1]):
        key=tuple(sorted((a,b)));ec[key]=ec.get(key,0)+1
for (a,b),count in ec.items():
    if count==1:faces.append([a,b,b+n,a+n])
me=bpy.data.meshes.new('Medic.SourceCell.LowPoly');me.from_pydata(vertices,[],faces);me.update()
ob=bpy.data.objects.new('Medic_Bald.SourceCellLowPoly',me);bpy.data.collections['04_MEDIC_Central_Connected_Mesh'].objects.link(ob)
me.materials.append(bpy.data.materials['Medic neutral clay'])
bm=bmesh.new();bm.from_mesh(me);bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.00001)
bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
for p in me.polygons:p.use_smooth=False
old=bpy.data.objects['Medic_Bald.CentralMesh'];old.hide_render=True;old.hide_set(True)
ob['method']='Original front cell vertices lifted in depth using independent lateral reference sections. Source x/z and face layout retained.'
ob['remaining']='Opposing source grids are inconsistent; rear/lateral edge correspondence requires seam reconciliation. No exact four-view topology claim.'
ob.show_wire=True;ob.show_all_edges=True
for o in S.objects:o.select_set(False)
ob.select_set(True);bpy.context.view_layer.objects.active=ob
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active;sp.shading.type='SOLID';sp.region_3d.view_location=(0,0,.87)
        sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y');sp.region_3d.view_distance=3.0;sp.region_3d.view_perspective='ORTHO'
bm=bmesh.new();bm.from_mesh(me)
audit={'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'reference_frames_unwarped':True,'source_cell_graphs':records,
       'central_vertices':len(bm.verts),'central_faces':len(bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'fallback_vertices':missing,
       'status':'Front cell low-poly shell. Four-view topology correspondence under review.'}
bm.free();(OUT/'source-cell-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
(OUT/'medic-source-cells.json').write_text(json.dumps({name:{'points':pp,'faces':ff} for name,(pp,ff) in graphs.items()}),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-bald-source-cell-lowpoly.blend'))
print('SOURCE_CELL_LOW_POLY',json.dumps(audit))
