import bpy,bmesh,json,math
import numpy as np
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:\Git Repository\Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Bald'
S=bpy.context.scene;ob=bpy.data.objects['Medic_Bald.SourceCellLowPoly']
data=json.loads((OUT/'medic-source-cells.json').read_text(encoding='utf-8'))
masks=np.load(str(OUT/'source_masks.npz'))
def span(name,py):
    v=masks[name][int(np.clip(round(py)-20,0,975))]
    x0={'Front':50,'Left':515,'Back':740,'Right':1220}[name]
    xx=np.flatnonzero(v)+x0
    return (xx[0],xx[-1]) if len(xx) else None
def depth(py):
    a=span('Left',py);b=span('Right',py)
    if not a or not b:return (-25,25)
    return ((a[0]-600+1305-b[1])/2,(a[1]-600+1305-b[0])/2)
def profile(px,py):
    row=masks['Front'][int(np.clip(round(py)-20,0,975))]
    xs=np.flatnonzero(row)+50
    groups=[g for g in np.split(xs,np.flatnonzero(np.diff(xs)>3)+1) if len(g)>1]
    if not groups:return (-.003,.003)
    g=min(groups,key=lambda g:max(g[0]-px,px-g[-1],0))
    cx=(g[0]+g[-1])/2;rx=max(2,(g[-1]-g[0])/2)
    a,b=depth(py);cy=(a+b)/2;ry=(b-a)/2
    if 210<py<558 and abs(cx-279)>82:
        cy=14;ry=min(ry,rx*.95)
    u=float(np.clip((px-cx)/rx,-1,1));dy=max(.35,ry*math.sqrt(max(0,1-u*u)))
    yf,yb=cy-dy,cy+dy
    if 235<py<325 and abs(cx-279)<40:
        w=math.sin(math.pi*(py-235)/90)**1.3
        pair=math.exp(-((abs(px-279)-34)/22)**2)
        yf+=(1-pair)*14*w*(1-u*u)**1.5
    if 405<py<500 and abs(cx-279)<40:
        yb-=8*math.sin(math.pi*(py-405)/95)*math.exp(-((px-279)/16)**2)
    return yf/550,yb/550
pp=data['Front']['points']
ff=data['Front']['faces']
# Split source vertices whose face fans meet only at one raster corner.
# Each shell then has a well-defined manifold boundary without moving source points.
incident={i:[] for i in range(len(pp))}
for fi,f in enumerate(ff):
    for i in f:incident[i].append(fi)
for i,face_ids in incident.items():
    pending=set(face_ids);fans=[]
    while pending:
        fan={pending.pop()};todo=list(fan)
        while todo:
            fi=todo.pop();adj=set(ff[fi]);adj.discard(i)
            for fj in list(pending):
                other=set(ff[fj]);other.discard(i)
                if adj & other:pending.remove(fj);fan.add(fj);todo.append(fj)
        fans.append(fan)
    for fan in fans[1:]:
        idx=len(pp);pp.append(pp[i].copy())
        for fi in fan:ff[fi]=[idx if j==i else j for j in ff[fi]]
n=len(pp);vs=[]
for layer in (0,1):
    for px,py in pp:
        vs.append(((px-279)/550,profile(px,py)[layer],(987-py)/550))
faces=[f[:] for f in ff]+[[i+n for i in reversed(f)] for f in ff]
counts={}
for f in ff:
    for a,b in zip(f,f[1:]+f[:1]):
        key=tuple(sorted((a,b)));counts[key]=counts.get(key,0)+1
for (a,b),count in counts.items():
    if count==1:faces.append([a,b,b+n,a+n])
me=bpy.data.meshes.new('Medic.ReferenceCells.ManifoldShell');me.from_pydata(vs,[],faces);me.update()
me.materials.append(bpy.data.materials['Medic neutral clay']);ob.data=me
# Smooth depth variation only, preserving every source front vertex and polygon.
adj=[set() for _ in vs]
for e in me.edges:
    a,b=e.vertices
    if (a<n)==(b<n):adj[a].add(b);adj[b].add(a)
ys=np.array([v.co.y for v in me.vertices])
for _ in range(2):
    new=ys.copy()
    for i,ns in enumerate(adj):
        if ns:new[i]=ys[i]*.8+np.mean(ys[list(ns)])*.2
    ys=new
for v,y in zip(me.vertices,ys):v.co.y=y
bm=bmesh.new();bm.from_mesh(ob.data)
bmesh.ops.dissolve_degenerate(bm,dist=.000001,edges=list(bm.edges))
bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(ob.data);bm.free()
for p in ob.data.polygons:p.use_smooth=False
ob.data.update();ob.show_wire=True
for o in S.objects:
    if o.type=='MESH':o.hide_render=o!=ob
S.render.engine='BLENDER_WORKBENCH';S.render.film_transparent=True
S.render.resolution_x=512;S.render.resolution_y=1024;S.render.resolution_percentage=100
S.display.shading.color_type='MATERIAL';S.display.shading.show_cavity=True
S.display.shading.show_object_outline=True
im=next(i for i in bpy.data.images if i.packed_file and i.size[:]==(1536,1024))
source=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1]
def save_image(name,arr):
    h,w=arr.shape[:2];i=bpy.data.images.new(name,width=w,height=h,alpha=True)
    i.pixels.foreach_set(np.ascontiguousarray(arr[::-1]).ravel());i.filepath_raw=str(OUT/name);i.file_format='PNG';i.save();return i
tiles=[];metrics={}
for name,cx in [('Front',279),('Left',600),('Back',976),('Right',1305)]:
    S.camera=bpy.data.objects['Medic.Review.'+name]
    path=OUT/('medic-'+name.lower()+'.png');S.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    img=bpy.data.images.load(str(path),check_existing=False)
    ren=np.array(img.pixels[:],dtype=np.float32).reshape(1024,512,4)[::-1]
    yy,xx=np.indices((1024,512));sy=np.clip(np.rint(yy-18.35).astype(int),0,1023)
    sx=np.clip(np.rint(xx-256+cx).astype(int),0,1535)
    ref=source[sy,sx].copy();alpha=ren[:,:,3:4]
    # Actual saved mesh render blended onto the untouched original image crop.
    overlay=ref.copy();overlay[:,:,:3]=ref[:,:,:3]*(1-alpha*.66)+ren[:,:,:3]*alpha*.66;overlay[:,:,3]=1
    save_image('overlay-'+name.lower()+'.png',overlay)
    tiles.append(overlay)
    x0={'Front':50,'Left':515,'Back':740,'Right':1220}[name]
    m=masks[name];rx=sx-x0;ry=sy-20
    valid=(rx>=0)&(rx<m.shape[1])&(ry>=0)&(ry<m.shape[0])
    target=np.zeros((1024,512),bool);target[valid]=m[ry[valid],rx[valid]]
    actual=ren[:,:,3]>.5
    metrics[name]={'silhouette_iou':round(float((target&actual).sum()/max(1,(target|actual).sum())),4)}
save_image('medic-fourview-overlays.png',np.concatenate(tiles,axis=1))
S.camera=bpy.data.objects['Medic.Review.Perspective'];S.render.resolution_x=850;S.render.resolution_y=1000
S.render.filepath=str(OUT/'medic-lowpoly-perspective.png');bpy.ops.render.render(write_still=True)
bm=bmesh.new();bm.from_mesh(ob.data)
metrics['mesh']={'vertices':len(bm.verts),'faces':len(bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)};bm.free()
(OUT/'fourview-review.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
ob['comparison']='Actual orthographic render overlays saved. Original image planes and stroke meshes unchanged.'
S.camera=bpy.data.objects['Medic.Review.Perspective']
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-bald-source-cell-lowpoly.blend'))
print('REVIEW',json.dumps(metrics))
