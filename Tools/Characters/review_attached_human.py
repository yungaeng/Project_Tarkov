import bpy,bmesh,numpy as np,json,math
from pathlib import Path
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
OUT=Path(r'F:/Git Repository/Project_Tarkov/Assets/ArtSource/Characters/ReferenceHuman20261211')
bpy.ops.wm.open_mainfile(filepath=str(OUT/'reference-human-fourview.blend'))
S=bpy.data.scenes['REFERENCE HUMAN | Four View Construction'];bpy.context.window.scene=S
body=bpy.data.objects['REFERENCE_HUMAN.Central_SourceCell_Mesh']
masks=np.load(OUT/'source_masks.npz')
d=json.loads((OUT/'source_graphs.json').read_text())['Front'];pp=d['points'];ff=d['faces']
edges=set()
for f in ff:
    edges.update(tuple(sorted((a,b))) for a,b in zip(f,f[1:]+f[:1]))
res=delaunay_2d_cdt([Vector(p) for p in pp],list(edges),[],0,.12)
pp=[list(p) for p in res[0]];ff=[]
for f in res[2]:
    p=np.array([pp[i] for i in f]);x,y=p.mean(0)
    if 0<=x<1536 and 0<=y<1024 and masks['Front'][int(y),int(x)]:ff.append(list(f))
# Join only triangulation diagonals. Original raster-traced cell borders remain.
constrained={tuple(sorted(e)) for e,orig in zip(res[1],res[4]) if orig}
me=bpy.data.meshes.new('Reconciled planar source cells');me.from_pydata([(x,y,0) for x,y in pp],[],ff);me.update()
bm=bmesh.new();bm.from_mesh(me);bm.verts.ensure_lookup_table()
de=[e for e in bm.edges if len(e.link_faces)==2 and tuple(sorted(v.index for v in e.verts)) not in constrained]
bmesh.ops.dissolve_edges(bm,edges=de,use_verts=False,use_face_split=False)
bm.to_mesh(me);bm.free()
pp=[(v.co.x,v.co.y) for v in me.vertices];ff=[list(p.vertices) for p in me.polygons]
# Compact the used graph.
used=sorted({v for f in ff for v in f});mp={v:i for i,v in enumerate(used)}
pp=[pp[i] for i in used];ff=[[mp[i] for i in f] for f in ff]
def spans(name,y):
    xs=np.flatnonzero(masks[name][int(np.clip(round(y),0,1023))]);return [(float(g[0]),float(g[-1])) for g in np.split(xs,np.where(np.diff(xs)>2)[0]+1) if len(g)>2]
def depth(y):
    a=spans('Left',y);b=spans('Right',y)
    if not a or not b:return -20,20
    la,lb=max(a,key=lambda p:p[1]-p[0]);ra,rb=max(b,key=lambda p:p[1]-p[0])
    return (la-624+1327-rb)/2,(lb-624+1327-ra)/2
counts={}
for f in ff:
    for a,b in zip(f,f[1:]+f[:1]):
        e=tuple(sorted((a,b)));counts[e]=counts.get(e,0)+1
boundary={v for e,c in counts.items() if c==1 for v in e}
front=[];back=[]
for i,(px,py) in enumerate(pp):
    gs=spans('Front',py) or spans('Front',py-2) or [(px-3,px+3)]
    lo,hi=min(gs,key=lambda a:max(a[0]-px,px-a[1],0));cx=(lo+hi)/2;rx=max((hi-lo)/2,1)
    yf,yb=depth(py);cy=(yf+yb)/2;ry=(yb-yf)/2
    if py>225 and abs(cx-273)>92 and py<575:
        cy=float(np.interp(py,[225,290,350,400,455,485,530,575],[8,12,17,16,12,5,0,-1]))
        ry=min(rx*.86,float(np.interp(py,[225,350,455,485,575],[33,26,17,14,6])))
    if 78<py<140 and abs(px-273)>44:cy=2;ry=min(ry,7)
    t=np.clip((px-cx)/rx,-1,1);dep=max(.8,ry*math.sqrt(max(0,1-t*t)))
    if i in boundary:dep=.8
    front.append(((px-273)/550,(cy-dep)/550,(987-py)/550))
    back.append(((px-273)/550,(cy+dep)/550,(987-py)/550))
n=len(pp);faces=ff+[[i+n for i in reversed(f)] for f in ff]
faces.extend([a,b,b+n,a+n] for (a,b),c in counts.items() if c==1)
new=bpy.data.meshes.new('Human closed original-cell surface');new.from_pydata(front+back,[],faces);new.update()
body.data=new;new.materials.append(bpy.data.materials['Neutral human clay'])
bm=bmesh.new();bm.from_mesh(new);bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
bm.to_mesh(new)
seen=set();components=[]
for v in bm.verts:
    if v in seen:continue
    todo=[v];seen.add(v);comp=[]
    while todo:
        v=todo.pop();comp.append(v)
        for e in v.link_edges:
            nv=e.other_vert(v)
            if nv not in seen:seen.add(nv);todo.append(nv)
    components.append(len(comp))
audit={'vertices':len(bm.verts),'faces':len(bm.faces),'triangles':sum(len(f.verts)-2 for f in bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges),'components':sorted(components,reverse=True)}
bm.free();(OUT/'audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8');print('AUDIT',audit,flush=True)
S.render.resolution_percentage=100;S.render.resolution_y=1024
S.render.film_transparent=True
for name,x0,x1,cx in [('Front',15,535,273),('Left',540,730,624),('Back',740,1245,995),('Right',1248,1430,1327),('Perspective',0,600,273)]:
    cam=bpy.data.objects['Human.Compare.'+name];S.camera=cam
    S.render.resolution_x=x1-x0
    if name!='Perspective':
        target=Vector((0,0,(987-512)/550))
        cam.location.z=target.z
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.ortho_scale=1024/550
        fr=cam.data.view_frame(scene=S);vh=max(v.y for v in fr)-min(v.y for v in fr)
        cam.data.ortho_scale*=1024/550/vh
        # Align the reference centre, which is not always at crop midpoint.
        mid=(x0+x1)/2;u=(mid-cx)/550
        if name=='Front':cam.location.x=u
        if name=='Back':cam.location.x=-u
        if name=='Left':cam.location.y=u
        if name=='Right':cam.location.y=-u
    S.render.filepath=str(OUT/(name.lower()+'.png'));bpy.ops.render.render(write_still=True)
S.camera=bpy.data.objects['Human.Compare.Perspective']
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'reference-human-fourview.blend'))
print('RENDERED_AND_SAVED',flush=True)
