"""Source-coordinate projection study. No procedural human primitives or voxel remesh.

Every face in the four reference planes comes from a drawn polygon cell.
The reconstructed shell preserves front-view coordinates; depth comes from side masks.
"""
import bpy,bmesh,numpy as np,math,json
from pathlib import Path
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/Traced'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
S=bpy.context.scene;S.render.engine='CYCLES';S.cycles.samples=12;S.cycles.use_denoising=True
S.view_settings.view_transform='AgX';S.render.resolution_x=2000;S.render.resolution_y=1000;S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
W=S.world;W.use_nodes=True
bg=next(n for n in W.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.20,.23,.28,1);bg.inputs[1].default_value=.4
def mat(name,c):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
    n=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');n.inputs['Base Color'].default_value=(*c,1);n.inputs['Roughness'].default_value=.8;return m
def object_mesh(name,vs,fs,coll=None):
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update();o=bpy.data.objects.new(name,me);(coll or S.collection).objects.link(o);return o
def graph(cells):
    points=[];faces=[];buckets={}
    # Average white-cell corners across the drawn line thickness, in pixel space.
    for cell in cells:
        f=[]
        for px,py in cell['corners']:
            bx,by=int(px//6),int(py//6);best=None;dist=5.5
            for i in range(bx-1,bx+2):
                for j in range(by-1,by+2):
                    for k in buckets.get((i,j),[]):
                        p=points[k];d=math.hypot(p[0]-px,p[1]-py)
                        if d<dist:best=k;dist=d
            if best is None:
                best=len(points);points.append([float(px),float(py)]);buckets.setdefault((bx,by),[]).append(best)
            f.append(best)
        f=list(dict.fromkeys(f))
        if len(f)>2:faces.append(f)
    # Insert intermediate corners on a shared straight segment (avoid T-junctions).
    for k,f in enumerate(faces):
        new=[]
        for a,b in zip(f,f[1:]+f[:1]):
            new.append(a);p=np.array(points[a]);q=np.array(points[b]);d=q-p;l=float(d@d)
            if l<16:continue
            extra=[]
            for ii,r in enumerate(points):
                if ii in [a,b]:continue
                v=np.array(r)-p;t=float(v@d/l)
                if .08<t<.92 and abs(v[0]*d[1]-v[1]*d[0])/math.sqrt(l)<1.8:extra.append((t,ii))
            new.extend(ii for _,ii in sorted(extra))
        faces[k]=list(dict.fromkeys(new))
    return points,faces
def intervals(row,start,end):
    xs=np.flatnonzero(row[start:end])+start
    if not len(xs):return []
    return [(int(g[0]),int(g[-1])) for g in np.split(xs,np.where(np.diff(xs)>5)[0]+1) if len(g)>3]
def span(mask,y,start,end,near=None):
    # Alpha silhouette contains both white faces and black drawn edges.
    y=max(0,min(mask.shape[0]-1,int(y)));groups=intervals(mask[y],start,end)
    if not groups:return (near-10,near+10) if near else (start,end)
    if near is None:return max(groups,key=lambda g:g[1]-g[0])
    return min(groups,key=lambda g:max(g[0]-near,near-g[1],0))

def rdp(p,eps=1.4):
    if len(p)<3:return p
    a=np.array(p[0]);b=np.array(p[-1]);v=b-a;den=max(float(np.linalg.norm(v)),1)
    ds=[abs((q[0]-a[0])*v[1]-(q[1]-a[1])*v[0])/den for q in p]
    i=int(np.argmax(ds))
    return rdp(p[:i+1],eps)[:-1]+rdp(p[i:],eps) if ds[i]>eps else [p[0],p[-1]]

def complete_graph(pp,ff,mask,x0,x1,top):
    # Explicit raster silhouette boundaries prevent a Delaunay fill across arm/leg gaps.
    m=mask.copy();m[:top]=False;m[995:]=False;m[:,:x0]=False;m[:,x1:]=False
    boundary={}
    for y,x in zip(*np.where(m)):
        if y==0 or not m[y-1,x]:boundary[(x,y)]=(x+1,y)
        if x==1535 or not m[y,x+1]:boundary[(x+1,y)]=(x+1,y+1)
        if y==1023 or not m[y+1,x]:boundary[(x+1,y+1)]=(x,y+1)
        if x==0 or not m[y,x-1]:boundary[(x,y+1)]=(x,y)
    edges=[]
    while boundary:
        start=next(iter(boundary));p=start;loop=[]
        while p in boundary:
            loop.append(p);p=boundary.pop(p)
            if p==start:break
        if len(loop)<30:continue
        mid=len(loop)//2;simple=rdp(loop[:mid+1])[:-1]+rdp(loop[mid:]+[loop[0]])[:-1]
        if len(simple)<3:continue
        base=len(pp);pp.extend(simple)
        edges.extend((base+i,base+(i+1)%len(simple)) for i in range(len(simple)))
    res=delaunay_2d_cdt([Vector(p) for p in pp],edges,ff,4,.8)
    outp=[list(v) for v in res[0]];outf=[]
    for f in res[2]:
        if len(f)<3:continue
        p=np.array([outp[i] for i in f]);c=p.mean(axis=0)
        xx,yy=int(round(c[0])),int(round(c[1]))
        if 0<=xx<1536 and 0<=yy<1024 and m[yy,xx]:outf.append(list(f))
    return outp,outf
names=['Engineer','Trainer','Merchant','Medic','Survivor']
skins=[(.57,.35,.23),(.46,.25,.13),(.60,.36,.20),(.78,.55,.43),(.58,.36,.25)]
hairs=[(.016,.012,.018),(.23,.072,.020),(.64,.36,.07),(.63,.49,.35),(.012,.011,.011)]
records=[];characters=[]
for idx,pth in enumerate(sorted(OUT.glob('*-cells.json'))):
    d=json.loads(pth.read_text(encoding='utf-8'));im=bpy.data.images.load(str(ROOT/'output/character_turnarounds'/d['source']))
    a=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1];mask=a[:,:,3]>.65
    # Direct drawing coordinate system: no per-character artistic rescale.
    px_per_m=500;floor=990
    name=names[idx];skin=mat(name+'.Skin',skins[idx]);hair=mat(name+'.Hair',hairs[idx])
    source=bpy.data.collections.new(name+'.SourcePolygonPlanes');S.collection.children.link(source);source.hide_render=True
    all_graph=[]
    for vi,view in enumerate(d['views']):
        pp,ff=graph(view['cells'])
        top=55 if idx in [1,2] else 0
        pp,ff=complete_graph(pp,ff,mask,*view['x_bounds'],top);all_graph.append((pp,ff))
        center=(view['x_bounds'][0]+view['x_bounds'][1])/2
        vs=[]
        for x,y in pp:
            u=(x-center)/px_per_m;z=(floor-y)/px_per_m
            vs.append([(u,0,z),(0,u,z),(-u,0,z),(0,-u,z)][vi])
        o=object_mesh(name+'.Trace.'+view['view'],vs,ff,source);o.location.x=(idx-2)*1.15;o.hide_render=True;o.hide_set(True)
        o['source']=d['source'];o['pixel_coordinate_vertices']=True
    # Front graph defines visible polygon coordinates exactly; side views supply depth.
    pp,ff=all_graph[0]
    front_center=(span(mask,500,0,500,260)[0]+span(mask,500,0,500,260)[1])/2
    # Source topologies disagree across views. Preserve them separately rather than silently
    # replacing the line layout with a generated common topology.
    vs=[];hairflags=[];measurements=[]
    for x,y in pp:
        l,r=span(mask,y,0,500,x);cx=(l+r)/2;rx=max((r-l)/2,3)
        sl,sr=span(mask,y,500,745);rl,rr=span(mask,y,1235,1536)
        depth=(sr-sl+rr-rl)/4/px_per_m
        # When a lateral limb is separate in front, its paired side silhouette is occluded.
        # Its front radius supplies its depth; this uncertainty is retained in metadata.
        if abs(cx-front_center)>75 and y>250:depth=min(depth,rx/px_per_m)
        u=max(-1,min(1,(x-cx)/rx));dy=depth*math.sqrt(max(0,1-u*u))
        vs.append(((x-front_center)/px_per_m,-dy,(floor-y)/px_per_m))
        # Hair-face classification only; it never moves source polygon vertices.
        hx=x-front_center
        ishair=(y<102 or (y<220 and abs(hx)>40))
        if name=='Engineer':ishair|=(y<440 and abs(hx)>60 and abs(hx)<115)
        if name=='Medic':ishair|=(y<230 and abs(hx)>47)
        hairflags.append(ishair)
        measurements.append([round(x,2),round(y,2),round(depth,4)])
    # Full opposing shell, preserving front topology (rear independent trace is retained).
    n=len(vs);vs+=[(x,-y,z) for x,y,z in vs]
    faces=list(ff)+[[i+n for i in reversed(f)] for f in ff]
    edges={}
    for f in ff:
        for a,b in zip(f,f[1:]+f[:1]):edges[tuple(sorted((a,b)))]=edges.get(tuple(sorted((a,b))),0)+1
    for (a,b),count in edges.items():
        if count==1:faces.append([a,b,b+n,a+n])
    o=object_mesh(name+'.ProjectedShell',vs,faces);o.data.materials.append(skin);o.data.materials.append(hair)
    for poly in o.data.polygons:poly.material_index=int(sum(hairflags[v%n] for v in poly.vertices)>len(poly.vertices)/2)
    o.location.x=(idx-2)*1.15
    # Merge only coincident drawing-derived seam vertices; never voxel-remesh or decimate.
    bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.001)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(o.data);bm.free();o.data.update()
    o['status']='projection study; source view topologies require manual correspondence'
    o['source']=d['source'];characters.append(o)
    records.append({'name':name,'vertices':len(o.data.vertices),'faces':len(o.data.polygons),'source_trace_faces':[len(x[1]) for x in all_graph],'projection_coordinates':measurements,'status':'Front-coordinate shell, not final welded four-view character. Opposing view topology unresolved.'})
    print('TRACED',name,len(o.data.vertices),flush=True)

def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
for name,loc,power,size in [('Key',(-3,-4,6),300,5),('Fill',(4,-3,4),180,4),('Rim',(0,3,5),350,4)]:
    ld=bpy.data.lights.new(name,'AREA');ld.energy=power;ld.shape='DISK';ld.size=size;o=bpy.data.objects.new(name,ld);S.collection.objects.link(o);o.location=loc;aim(o,(0,0,1))
bpy.ops.object.camera_add(location=(0,-10,1));cam=bpy.context.object;cam.data.type='ORTHO';cam.data.ortho_scale=6.2;S.camera=cam;aim(cam,(0,0,1))
S.render.filepath=str(OUT/'traced-lineup-front.png')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'traced-projection-study.blend'))
bpy.ops.render.render(write_still=True)
cam.location=(3,-10,3);aim(cam,(0,0,1));S.render.filepath=str(OUT/'traced-lineup-angle.png');bpy.ops.render.render(write_still=True)
(OUT/'trace-audit.json').write_text(json.dumps({'status':'Incomplete projection study; not final character assets','characters':records},indent=2),encoding='utf-8')
print('STUDY_SAVED',flush=True)
