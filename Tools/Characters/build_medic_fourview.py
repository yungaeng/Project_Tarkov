"""Trace the immutable medic turnaround and loft a four-view fitted study in Blender.
Run in Blender's Python context. All dimensions derive from source pixels.
"""
import bpy, bmesh, math, json, hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector

ROOT = Path(r'F:\Git Repository\Project_Tarkov')
OUT = ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Bald'
OUT.mkdir(parents=True, exist_ok=True)
SOURCE = ROOT/'docs/img/새 폴더/04_medic_bald_v2.png'
SCALE, FLOOR = 550., 987.
VIEWS = [('Front',50,505,279,(0,-.65,0)),
         ('Left',515,685,600,(-.65,0,0)),
         ('Back',740,1210,976,(0,.65,0)),
         ('Right',1220,1390,1305,(.65,0,0))]
# Start a separate scene. The previously open native file is already saved.
if bpy.data.is_dirty:
    raise RuntimeError('Current file has unsaved edits; preserve them before starting.')
S = bpy.data.scenes.new('Medic Four View Construction')
bpy.context.window.scene=S
S.unit_settings.system='METRIC'
def coll(name):
    c=bpy.data.collections.new(name);S.collection.children.link(c);return c
frames=coll('01_REFERENCE_Four_Planar_Mesh_Frames')
silhouettes=coll('02_REFERENCE_Filled_Planar_Silhouettes')
parts=coll('03_CONSTRUCTION_Editable_Lofts')
final=coll('04_MEDIC_Central_Connected_Mesh')
studio=coll('05_REVIEW_Orthographic_Cameras')
def mesh(name,vs,fs,col,es=[]):
    me=bpy.data.meshes.new(name);me.from_pydata(vs,es,fs);me.update()
    ob=bpy.data.objects.new(name,me);col.objects.link(ob);return ob
def material(name,c):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
    bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value=(*c,1);bs.inputs['Roughness'].default_value=.7
    return m
clay=material('Medic neutral clay',(.56,.63,.69))
im=bpy.data.images.load(str(SOURCE));im.pack();im.use_fake_user=True
rgba=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1]
gray=rgba[:,:,:3].mean(2)
def dilate(m,r):
    p=np.pad(m,r);return np.logical_or.reduce([p[y:y+m.shape[0],x:x+m.shape[1]] for y in range(2*r+1) for x in range(2*r+1)])
def erode(m,r):
    p=np.pad(m,r);return np.logical_and.reduce([p[y:y+m.shape[0],x:x+m.shape[1]] for y in range(2*r+1) for x in range(2*r+1)])
def fill_holes(m):
    # Flood only the background from the border; the drawing's internal grid is filled.
    h,w=m.shape;seen=m.copy();todo=[]
    for x in range(w):
        for y in (0,h-1):
            if not seen[y,x]:seen[y,x]=True;todo.append((y,x))
    for y in range(h):
        for x in (0,w-1):
            if not seen[y,x]:seen[y,x]=True;todo.append((y,x))
    while todo:
        y,x=todo.pop()
        for yy,xx in ((y-1,x),(y+1,x),(y,x-1),(y,x+1)):
            if 0<=yy<h and 0<=xx<w and not seen[yy,xx]:
                seen[yy,xx]=True;todo.append((yy,xx))
    return m | ~seen
def skeleton(m):
    m=np.pad(m,1)
    for _ in range(45):
        changed=False
        for step in range(2):
            p=[m[:-2,1:-1],m[:-2,2:],m[1:-1,2:],m[2:,2:],m[2:,1:-1],m[2:,:-2],m[1:-1,:-2],m[:-2,:-2]]
            n=sum(a.astype(np.uint8) for a in p)
            t=sum((~p[i]&p[(i+1)%8]).astype(np.uint8) for i in range(8))
            guard=(~(p[0]&p[2]&p[4])&~(p[2]&p[4]&p[6])) if step==0 else (~(p[0]&p[2]&p[6])&~(p[0]&p[4]&p[6]))
            rm=m[1:-1,1:-1]&(n>=2)&(n<=6)&(t==1)&guard
            if rm.any():changed=True;m[1:-1,1:-1][rm]=False
        if not changed:break
    return m[1:-1,1:-1]
def coord(name,x,y,cx):
    u=(x-cx)/SCALE;z=(FLOOR-y)/SCALE
    return {'Front':(u,0,z),'Left':(0,u,z),'Back':(-u,0,z),'Right':(0,-u,z)}[name]
masks={};provenance={}
for name,x0,x1,cx,loc in VIEWS:
    raw=gray[20:996,x0:x1]
    mask=fill_holes(erode(dilate(raw>.78,3),3));masks[name]=mask
    ink=skeleton((raw<.34)&dilate(raw>.80,4))
    pts=np.argwhere(ink);ids={tuple(p):i for i,p in enumerate(pts)}
    vs=[coord(name,x+x0,y+20,cx) for y,x in pts];es=[]
    for i,(y,x) in enumerate(pts):
        for dy,dx in ((0,1),(1,0),(1,1),(1,-1)):
            j=ids.get((y+dy,x+dx))
            if j is not None and not (dy and dx and ((y,x+dx) in ids or (y+dy,x) in ids)):es.append((i,j))
    ob=mesh('Medic.'+name+'.SourceStrokeFrame',vs,[],frames,es);ob.location=loc
    ob.display_type='WIRE';ob.show_in_front=True;ob.hide_render=True;ob.hide_select=True
    ob.lock_location=(True,)*3;ob.lock_rotation=(True,)*3;ob.lock_scale=(True,)*3
    ob['source_sha256']=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    ob['source_origin_pixels']=[cx,FLOOR];ob['pixels_per_metre']=SCALE
    # Filled quad mesh, independent of the 3D mesh, for inspecting the actual outline.
    vs=[];fs=[];lookup={};step=3
    for y in range(0,mask.shape[0]-step,step):
        for x in range(0,mask.shape[1]-step,step):
            if mask[y:y+step,x:x+step].mean()<.5:continue
            f=[]
            for xx,yy in ((x,y),(x+step,y),(x+step,y+step),(x,y+step)):
                if (xx,yy) not in lookup:
                    lookup[(xx,yy)]=len(vs);vs.append(coord(name,xx+x0,yy+20,cx))
                f.append(lookup[(xx,yy)])
            fs.append(f)
    flat=mesh('Medic.'+name+'.FilledSilhouette',vs,fs,silhouettes);flat.location=loc
    flat.hide_select=True;flat.hide_render=True
    provenance[name]={'stroke_vertices':len(pts),'stroke_edges':len(es),'silhouette_quads':len(fs),'origin':[cx,FLOOR]}
silhouettes.hide_viewport=True;silhouettes.hide_render=True
def bounds(name,py,lo=None,hi=None):
    vi=next(v for v in VIEWS if v[0]==name);x0=vi[1]
    yy=int(np.clip(round(py)-20,0,975));row=masks[name][yy].copy()
    if lo is not None:row[:max(0,int(lo-x0))]=False
    if hi is not None:row[max(0,int(hi-x0)):]=False
    xs=np.flatnonzero(row)
    return (xs[0]+x0,xs[-1]+x0) if len(xs) else None
def depth(py):
    l=bounds('Left',py);r=bounds('Right',py)
    if not l or not r:return (-30.,30.)
    return ((l[0]-600+1305-r[1])/2,(l[1]-600+1305-r[0])/2)
N=32;made=[]
def loft(name,rows,side=1,fit=None):
    dense=[]
    for a,b in zip(rows,rows[1:]):
        steps=max(1,math.ceil(abs(b[0]-a[0])/10))
        for i in range(steps):dense.append(np.array(a)*(1-i/steps)+np.array(b)*i/steps)
    dense.append(np.array(rows[-1]));vs=[];fs=[]
    for py,cx,rx,front,back in dense:
        if fit in ('core','leg'):
            front,back=depth(py)
        for j in range(N):
            t=2*math.pi*j/N;xx=rx*math.cos(t)
            x=side*(cx-279+xx)/SCALE
            y=((front+back)/2+(back-front)/2*math.sin(t))/SCALE
            if fit=='core' and 235<py<325 and math.sin(t)<0:
                # Paired breast volumes and sternum; the profile remains bounded by the traced side.
                w=math.sin(math.pi*(py-235)/90)**1.3
                pair=math.exp(-((abs(xx)-34)/22)**2)
                y+=(1-pair)*14*w*(-math.sin(t))**3/SCALE
            if fit=='core' and 405<py<503 and math.sin(t)>0:
                w=math.sin(math.pi*(py-405)/98)
                y-=9*w*math.exp(-(xx/16)**2)*math.sin(t)**3/SCALE
            vs.append((x,y,(FLOOR-py)/SCALE))
    for i in range(len(dense)-1):
        for j in range(N):fs.append((i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j))
    fs += [tuple(reversed(range(N))),tuple((len(dense)-1)*N+j for j in range(N))]
    ob=mesh('Medic.'+name,vs,fs,parts);ob.data.materials.append(clay)
    bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(ob.data);bm.free()
    ob['method']='32-point sections of independently traced reference projections'
    made.append(ob);return ob
# Every row is (source y, front centre, front radius, side front offset, side back offset).
core=[(32,279,2,0,0),(36,279,20,0,0),(48,279,34,0,0),(65,279,44,0,0),
      (85,279,48,0,0),(105,279,46,0,0),(125,279,41,0,0),(145,279,32,0,0),
      (159,279,17,0,0),(170,279,23,0,0),(186,279,25,0,0),(197,279,43,0,0),
      (208,279,70,0,0),(225,279,76,0,0),(245,279,70,0,0),(270,279,66,0,0),
      (295,279,61,0,0),(325,279,53,0,0),(351,279,47,0,0),(371,279,54,0,0),
      (400,279,72,0,0),(430,279,86,0,0),(460,279,94,0,0),(480,279,94,0,0),
      (490,279,65,0,0),(499,279,28,0,0),(505,279,1,0,0)]
loft('Core',core,fit='core')
for side,label in ((1,'L'),(-1,'R')):
    leg=[(437,226,32,0,0),(465,226,43,0,0),(495,226,46,0,0),(530,225,43,0,0),
         (570,226,38,0,0),(610,231,30,0,0),(650,235,24,0,0),(680,233,23,0,0),
         (710,228,28,0,0),(745,226,32,0,0),(775,226,30,0,0),(815,226,25,0,0),
         (855,226,19,0,0),(895,226,16,0,0),(923,227,20,0,0),(945,224,23,0,0),
         (965,222,28,0,0),(980,222,30,0,0),(987,222,25,0,0)]
    loft(label+'.Leg',leg,side,fit='leg')
    loft(label+'.Arm',[(211,211,20,-9,45),(230,201,25,-14,48),(255,191,24,-10,48),
         (285,180,23,-8,45),(315,166,22,-6,43),(338,151,20,-7,40),
         (360,140,23,-8,39),(385,125,23,-6,37),(410,110,19,-2,33),
         (437,96,15,2,29),(458,88,12,4,26),(472,84,12,4,26)],side)
    loft(label+'.Palm',[(456,88,11,4,27),(475,81,16,2,29),(491,80,17,1,29),
         (509,78,15,1,28),(520,78,12,2,26)],side)
    fingers=[[(499,69,5),(517,68,5),(534,74,4),(546,83,3),(550,85,1.5)],
             [(506,77,4.6),(524,76,4.5),(539,81,3.6),(548,86,2)],
             [(506,85,4.6),(521,84,4.3),(533,87,3.3),(539,90,1.8)],
             [(503,91,4),(516,90,3.7),(526,93,2.5)],
             [(480,92,6.5),(493,98,6),(509,98,4.5),(518,95,2.5)]]
    for j,pts in enumerate(fingers):
        loft(label+'.Finger'+str(j+1),[(y,x,r,13-r,13+r) for y,x,r in pts],side)
    loft(label+'.Ear',[(100,329,2,-2,4),(106,331,5,-6,10),(116,330,6,-8,13),
         (127,326,5,-7,10),(132,323,2,-3,6)],side)
parts.hide_render=True
# Retain the editable surface sections; union copies into the centre mesh.
copies=[]
for o in made:
    cp=o.copy();cp.data=o.data.copy();final.objects.link(cp);copies.append(cp)
base=copies[0];base.name='Medic_Bald.CentralMesh'
bpy.context.view_layer.objects.active=base;base.select_set(True)
union=[]
for ob in copies[1:]:
    mod=base.modifiers.new('Anatomical union','BOOLEAN');mod.operation='UNION';mod.solver='EXACT';mod.object=ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    union.append(ob.name);bpy.data.objects.remove(ob,do_unlink=True)
bm=bmesh.new();bm.from_mesh(base.data)
bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.00001)
bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(base.data);bm.free()
parts.hide_viewport=True
for p in base.data.polygons:p.use_smooth=True
base['reference']=str(SOURCE)
base['pose_note']='Source front/back use A-pose; side arms are lowered. Body is fitted in all views; arm pose follows front/back.'
base['construction']='Immutable planar ink meshes and silhouette meshes -> anatomical section lofts -> exact connected union.'
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
cameras={}
for name,loc in [('Front',(0,-5,.897)),('Back',(0,5,.897)),('Left',(-5,0,.897)),('Right',(5,0,.897)),('Perspective',(3,-5,2.4))]:
    cd=bpy.data.cameras.new('Medic.Review.'+name);cd.type='ORTHO';cd.ortho_scale=1.862
    cam=bpy.data.objects.new(cd.name,cd);studio.objects.link(cam);cam.location=loc;aim(cam,(0,0,.897));cameras[name]=cam
S.camera=cameras['Perspective']
for name,loc,power in [('Key',(-3,-4,5),500),('Fill',(3,-2,3),250),('Rim',(0,3,4),400)]:
    ld=bpy.data.lights.new(name,'AREA');ld.energy=power;ld.shape='DISK';ld.size=4
    o=bpy.data.objects.new(name,ld);studio.objects.link(o);o.location=loc;aim(o,(0,0,.9))
S.world=bpy.data.worlds.new('Medic studio');S.world.color=(.2,.2,.2)
try:S.render.engine='BLENDER_WORKBENCH'
except TypeError:pass
S.display.shading.light='STUDIO';S.display.shading.color_type='MATERIAL'
S.display.shading.show_shadows=True;S.display.shading.show_cavity=True
S.render.film_transparent=True
S.render.resolution_x=512;S.render.resolution_y=1024;S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
S.view_settings.view_transform='Standard'
S['reference_sha256']=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
S['source_conflict']='Opposing outlines differ slightly and arms change pose in the source; exact four-view pixel equality is impossible.'
for o in S.objects:o.select_set(False)
base.select_set(True);bpy.context.view_layer.objects.active=base
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active;sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
        sp.region_3d.view_location=(0,0,.87);sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y')
        sp.region_3d.view_distance=3.2;sp.region_3d.view_perspective='ORTHO';sp.overlay.show_extras=False
np.savez_compressed(str(OUT/'source_masks.npz'),**masks)
(OUT/'reference-provenance.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-bald-fourview.blend'))
print('MEDIC_BUILT',len(base.data.vertices),len(base.data.polygons),str(OUT))
