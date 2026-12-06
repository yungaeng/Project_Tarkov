"""Immutable original PNG, source-ink meshes and original polygon-cell planes."""
import bpy,bmesh,numpy as np,math,json,ast,hashlib
from pathlib import Path
from collections import deque
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
ROOT=Path(r'F:\Git Repository\Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Hair'
OUT.mkdir(parents=True,exist_ok=True)
SOURCE=ROOT/'docs/img/새 폴더/04_medic_hair_v2.png'
BODY_SOURCE=ROOT/'docs/img/새 폴더/04_medic.png'
S=bpy.context.scene
SCALE=1700.;ANCHOR=3089.45
VIEWS=[('Front',20,558,296,(0,-.55,0)),('Left',570,1090,790,(.55,0,0)),
       ('Back',1110,1625,1367,(0,.55,0)),('Right',1630,2150,1930,(-.55,0,0))]
body=bpy.data.objects['Medic_Bald.FourViewLowPoly']
body['hair_start_coordinates_sha256']=hashlib.sha256(np.array([v.co[:] for v in body.data.vertices],dtype=np.float64).tobytes()).hexdigest()
im=bpy.data.images.load(str(SOURCE),check_existing=True);im.pack();im.use_fake_user=True
full=bpy.data.images.load(str(BODY_SOURCE),check_existing=True);full.pack();full.use_fake_user=True
w,h=im.size;P=np.array(im.pixels[:],dtype=np.float32).reshape(h,w,4)[::-1]
alpha=P[:,:,3]>.5;gray=P[:,:,:3].mean(2)
for filename,names in [('trace_turnaround_cells.py',['hull']),('trace_hair_design_surfaces.py',['rdp','boundary_loops']),('build_medic_fourview.py',['dilate','erode','skeleton'])]:
    tree=ast.parse((ROOT/'Tools/Characters'/filename).read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node,ast.FunctionDef) and node.name in names:
            exec(compile(ast.Module(body=[node],type_ignores=[]),filename,'exec'))
def coll(name):
    old=bpy.data.collections.get(name)
    if old:
        for ob in list(old.objects):bpy.data.objects.remove(ob,do_unlink=True)
        bpy.data.collections.remove(old)
    c=bpy.data.collections.new(name);S.collection.children.link(c);return c
frames=coll('HAIR_01_ORIGINAL_Unwarped_PNG_and_Stroke_Frames')
planes=coll('HAIR_02_ORIGINAL_Source_Polygon_Planes')
def coordinate(name,px,py,cx):
    u=(px-cx)/SCALE;z=(ANCHOR-py)/SCALE
    return {'Front':(u,0,z),'Back':(-u,0,z),'Left':(0,u,z),'Right':(0,-u,z)}[name]
report={};graphs={}
for name,x0,x1,cx,loc in VIEWS:
    raw=P[65:590,x0:x1];a=raw[:,:,3]>.5;g=raw[:,:,:3].mean(2)
    # Exact source-pixel ink. This frame never depends on the 3D reconstruction.
    ink=skeleton(a&(g<.4)&dilate(a&(g>.8),4))
    pts=np.argwhere(ink);ids={tuple(p):i for i,p in enumerate(pts)}
    vs=[coordinate(name,x+x0,y+65,cx) for y,x in pts];edges=[]
    for i,(y,x) in enumerate(pts):
        for dy,dx in ((0,1),(1,0),(1,1),(1,-1)):
            j=ids.get((y+dy,x+dx))
            if j is not None and not (dy and dx and ((y,x+dx) in ids or (y+dy,x) in ids)):edges.append((i,j))
    me=bpy.data.meshes.new('Medic.Hair.'+name+'.OriginalInk');me.from_pydata(vs,edges,[]);me.update()
    o=bpy.data.objects.new(me.name,me);frames.objects.link(o);o.location=loc;o.hide_render=True;o.hide_select=True;o.show_in_front=True;o.display_type='WIRE'
    o.lock_location=(True,)*3;o.lock_rotation=(True,)*3;o.lock_scale=(True,)*3
    o['source_sha256']=hashlib.sha256(SOURCE.read_bytes()).hexdigest();o['source_pixels_per_metre']=SCALE;o['source_origin']=[cx,ANCHOR]
    o['geometry_sha256']=hashlib.sha256(np.array(vs,dtype=np.float64).tobytes()).hexdigest()
    # Image plane with exact original UVs, independently inspectable.
    pix=[(x0,590),(x1,590),(x1,65),(x0,65)];iv=[coordinate(name,x,y,cx) for x,y in pix]
    mi=bpy.data.meshes.new('Medic.Hair.'+name+'.OriginalPNG');mi.from_pydata(iv,[],[(0,1,2,3)]);mi.update();uv=mi.uv_layers.new(name='Original_Pixel_UV')
    for loop,(x,y) in zip(mi.loops,pix):uv.data[loop.index].uv=(x/w,1-y/h)
    mat=bpy.data.materials.new('Medic.Hair.OriginalPNG.'+name);mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear()
    tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im;em=nt.nodes.new('ShaderNodeEmission');nt.links.new(tex.outputs['Color'],em.inputs['Color'])
    out=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(em.outputs[0],out.inputs['Surface']);mi.materials.append(mat)
    oi=bpy.data.objects.new(mi.name,mi);frames.objects.link(oi);oi.location=loc;oi.hide_render=True;oi.hide_select=True;oi.hide_set(True)
    oi['no_warp']='Original PNG UV crop; common uniform pixel scale, no fitting to output mesh.'
    # Trace white source cells, preserving the drawing's internal face layout.
    white=a&(g>.80);work=white.copy();cells=[];labels=np.full(a.shape,-1,dtype=np.int32)
    for yy in range(work.shape[0]):
        for xx in range(work.shape[1]):
            if not work[yy,xx]:continue
            todo=[(yy,xx)];work[yy,xx]=False;edge=[];count=0;component=[]
            while todo:
                y,x=todo.pop();count+=1;component.append((y,x));onedge=False
                for dy,dx in ((0,1),(1,0),(0,-1),(-1,0)):
                    ny,nx=y+dy,x+dx
                    if not(0<=ny<work.shape[0] and 0<=nx<work.shape[1]):onedge=True;continue
                    if work[ny,nx]:work[ny,nx]=False;todo.append((ny,nx))
                    elif not white[ny,nx]:onedge=True
                if onedge:edge.append((x,y))
            if 20<count<22000:
                poly=hull(edge)
                if len(poly)>2:
                    for y,x in component:labels[y,x]=len(cells)
                    cells.append(poly)
    pp=[];ff=[];buckets={}
    def index(p,merge=True):
        x,y=p;bx,by=int(x//5),int(y//5)
        if merge:
            best=None;distance=3.4
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    for k in buckets.get((bx+dx,by+dy),[]):
                        d=math.dist(pp[k],p)
                        if d<distance:best=k;distance=d
            if best is not None:return best
        k=len(pp);pp.append([float(x),float(y)]);buckets.setdefault((bx,by),[]).append(k);return k
    for poly in cells:
        f=list(dict.fromkeys(index(p) for p in poly))
        if len(f)>2:ff.append(f)
    constraints=[]
    for loop in boundary_loops(a):
        ids2=[index(p,False) for p in loop]
        constraints.extend((i,j) for i,j in zip(ids2,ids2[1:]+ids2[:1]))
    result=delaunay_2d_cdt([Vector(p) for p in pp],constraints,ff,0,.6)
    op=np.array([v[:] for v in result[0]]);faces=[];tags=[]
    safe=dilate(a,2)
    for fi,f in enumerate(result[2]):
        ar=op[list(f)];c=ar.mean(0);x,y=np.floor(c).astype(int)
        if not(0<=x<a.shape[1] and 0<=y<a.shape[0] and a[y,x]):continue
        valid=True
        for p,q in zip(ar,np.roll(ar,-1,axis=0)):
            count=max(3,int(np.linalg.norm(p-q)/2));t=np.linspace(0,1,count)
            xy=np.rint(p[None,:]*(1-t[:,None])+q[None,:]*t[:,None]).astype(int)
            xx=np.clip(xy[:,0],0,a.shape[1]-1);yy=np.clip(xy[:,1],0,a.shape[0]-1)
            if np.mean(~safe[yy,xx])>.16:valid=False;break
        if valid:
            faces.append(list(f));tags.append(int(labels[y,x]))
    used=sorted({i for f in faces for i in f});remap={i:j for j,i in enumerate(used)}
    points=[[float(op[i,0]+x0),float(op[i,1]+65)] for i in used];faces=[[remap[i] for i in f] for f in faces]
    # Fill the ink-width gaps too, then restore each original cell's polygon
    # by removing only diagonals internal to that source cell.
    temp=bpy.data.meshes.new('HairCellConnectivity');temp.from_pydata([(x,y,0) for x,y in points],[],faces);temp.update()
    bm=bmesh.new();bm.from_mesh(temp);layer=bm.faces.layers.int.new('source_cell')
    for f,tag in zip(bm.faces,tags):f[layer]=tag
    diagonals=[e for e in bm.edges if len(e.link_faces)==2 and e.link_faces[0][layer]>=0 and e.link_faces[0][layer]==e.link_faces[1][layer]]
    if diagonals:bmesh.ops.dissolve_edges(bm,edges=diagonals,use_verts=False,use_face_split=False)
    # Opposite white-cell corners lie on either side of the same black stroke.
    # Reconcile that stroke width into shared mesh nodes, instead of retaining
    # separate nearly coincident cards and long thin filler triangles.
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=5.0)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.05)
    # A merged ink-width triangle can duplicate a neighbouring face. Retain
    # one cell on each geometric side of a shared planar edge.
    duplicate=[];seen=set()
    for f in bm.faces:
        key=tuple(sorted(id(v) for v in f.verts))
        if key in seen:duplicate.append(f)
        else:seen.add(key)
    if duplicate:bmesh.ops.delete(bm,geom=duplicate,context='FACES_ONLY')
    for _ in range(4):
        remove=set()
        for e in bm.edges:
            if len(e.link_faces)<=2:continue
            p,q=e.verts[0].co,e.verts[1].co;d=q-p;sides={-1:[],1:[]}
            for f in e.link_faces:
                c=f.calc_center_median()-p;side=1 if d.x*c.y-d.y*c.x>=0 else -1;sides[side].append(f)
            for fs in sides.values():
                fs.sort(key=lambda f:f.calc_area(),reverse=True);remove.update(fs[1:])
        if not remove:break
        bmesh.ops.delete(bm,geom=list(remove),context='FACES_ONLY')
    loose=[v for v in bm.verts if not v.link_faces]
    if loose:bmesh.ops.delete(bm,geom=loose,context='VERTS')
    bm.verts.ensure_lookup_table();bm.verts.index_update()
    points=[[float(v.co.x),float(v.co.y)] for v in bm.verts];faces=[[v.index for v in f.verts] for f in bm.faces]
    bm.free();bpy.data.meshes.remove(temp)
    # Split a touching-only corner into separate face fans before thickness.
    incident={i:[] for i in range(len(points))}
    for fi,f in enumerate(faces):
        for i in f:incident[i].append(fi)
    for i,fs in incident.items():
        pending=set(fs);fans=[]
        while pending:
            fan={pending.pop()};todo=list(fan)
            while todo:
                fi=todo.pop();near=set(faces[fi])-{i}
                for fj in list(pending):
                    if near&(set(faces[fj])-{i}):pending.remove(fj);fan.add(fj);todo.append(fj)
            fans.append(fan)
        for fan in fans[1:]:
            j=len(points);points.append(points[i][:])
            for fi in fan:faces[fi]=[j if v==i else v for v in faces[fi]]
    graphs[name]={'points':points,'faces':faces,'cx':cx,'crop':[x0,65,x1,590]}
    pv=[coordinate(name,x,y,cx) for x,y in points];mp=bpy.data.meshes.new('Medic.Hair.'+name+'.SourceCells');mp.from_pydata(pv,[],faces);mp.update()
    po=bpy.data.objects.new(mp.name,mp);planes.objects.link(po);po.location=loc;po.display_type='WIRE';po.hide_render=True;po.hide_select=True;po.show_in_front=True
    po['source_coordinate_vertices']=True;po['construction']='Independent original alpha silhouette and source polygon cell corners.'
    report[name]={'ink_vertices':len(pts),'drawn_cells':len(cells),'polygon_vertices':len(points),'polygon_faces':len(faces)}
    print('HAIR_TRACE',name,report[name])
planes.hide_viewport=True;planes.hide_render=True
(OUT/'original-hair-cell-graphs.json').write_text(json.dumps(graphs),encoding='utf-8')
(OUT/'original-frame-provenance.json').write_text(json.dumps({'source':str(SOURCE),'sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'uniform_pixels_per_metre':SCALE,'anchor':ANCHOR,'views':report},indent=2),encoding='utf-8')
np.savez_compressed(str(OUT/'source-alpha.npz'),alpha=alpha)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hair-01-original-four-frames.blend'))
print('HAIR_FRAMES_SAVED')
