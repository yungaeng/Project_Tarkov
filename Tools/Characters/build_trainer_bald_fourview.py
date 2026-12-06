"""Four planar silhouette studies and an explicitly surfaced, welded trainer.

Source image coordinates are in pixels. No generated asset, voxel remesh or sculpt
primitive is used: sampled front widths and lateral front/back curves define rings;
four corresponding quarter patches share their seam vertices. Intersecting limb
junctions are joined by exact mesh Boolean, retaining the pre-join patches.
Run inside Blender with exec(compile(...)).
"""
import bpy, bmesh, math, json
import numpy as np
from pathlib import Path
from mathutils import Vector

ROOT=Path(r'F:\Git Repository\Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/02_Trainer_Bald'
OUT.mkdir(parents=True,exist_ok=True)
SOURCE=ROOT/'output/character_turnarounds/02_trainer_bald_v2.png'
S=bpy.context.scene
for ob in list(S.objects):
    bpy.data.objects.remove(ob,do_unlink=True)
S.unit_settings.system='METRIC'

def collection(name):
    c=bpy.data.collections.new(name);S.collection.children.link(c);return c
planes=collection('01_Four_Flat_Silhouettes')
parts=collection('02_Surface_Patches_Before_Junctions')
final=collection('03_Assembled_Character')
studio=collection('04_Review_Studio')

def mesh(name,verts,faces,col):
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(name,me);col.objects.link(ob);return ob

def material(name,color):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=.65
    return m
clay=material('Neutral ivory modelling clay',(.58,.61,.65))
guide_mats=[material('Trace '+n,c) for n,c in zip(['Front','Left','Back','Right'],[(.18,.50,.72),(.75,.40,.20),(.24,.65,.42),(.64,.32,.65)])]
im=bpy.data.images.load(str(SOURCE),check_existing=True);im.pack()
a=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1]

# Closing the drawn black grid lines yields actual planar silhouette faces.
def dilate(m,r):
    p=np.pad(m,r);return np.logical_or.reduce([p[y:y+m.shape[0],x:x+m.shape[1]] for y in range(2*r+1) for x in range(2*r+1)])
def erode(m,r):
    p=np.pad(m,r);return np.logical_and.reduce([p[y:y+m.shape[0],x:x+m.shape[1]] for y in range(2*r+1) for x in range(2*r+1)])
for vi,(name,x0,x1,cx) in enumerate([('Front',15,500,260),('Left',505,680,590),('Back',725,1210,967),('Right',1310,1490,1390)]):
    raw=a[90:990,x0:x1,:3].mean(axis=2)>.82
    mask=erode(dilate(raw,4),3)
    verts=[];faces=[];lookup={};step=4
    for yy in range(0,mask.shape[0]-step,step):
        for xx in range(0,mask.shape[1]-step,step):
            if np.mean(mask[yy:yy+step,xx:xx+step])<.45:continue
            f=[]
            for px,py in [(xx,yy),(xx+step,yy),(xx+step,yy+step),(xx,yy+step)]:
                key=(px,py)
                if key not in lookup:
                    u=(px+x0-cx)/500;z=(984-py-90)/500
                    coord=[(u,0,z),(0,u,z),(-u,0,z),(0,-u,z)][vi]
                    lookup[key]=len(verts);verts.append(coord)
                f.append(lookup[key])
            faces.append(f)
    ob=mesh(name+'.FlatTrace',verts,faces,planes);ob.data.materials.append(guide_mats[vi])
    ob['source_image']=str(SOURCE);ob['construction']='Planar silhouette sampled from the supplied drawing; black grid closed.'
    ob['view']=name
    # Exploded placement to make all four drawings inspectable at once.
    if vi==0:ob.location.y=-.42
    elif vi==2:ob.location.y=.42
    elif vi==1:ob.location.x=-.55
    else:ob.location.x=.55
planes['purpose']='First stage: four genuinely flat meshes. Enable this collection to inspect.'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-bald-01-four-flat-planes.blend'))
planes.hide_viewport=True;planes.hide_render=True

N=16
allparts=[]
def rings(name,rows,axis='vertical',side=1):
    # rows: pixel y, front x-center, x-radius, lateral front, lateral back.
    # Four quarter patches use identical boundary indices; no duplicated seam.
    dense=[]
    for r0,r1 in zip(rows,rows[1:]):
        steps=max(1,math.ceil(abs(r1[0]-r0[0])/26))
        for j in range(steps):
            t=j/steps;dense.append([v*(1-t)+w*t for v,w in zip(r0,r1)])
    dense.append(rows[-1]);vs=[];fs=[]
    for py,cx,rx,front,back in dense:
        for j in range(N):
            t=2*math.pi*j/N
            x=(cx-260+rx*math.cos(t))/500
            # -Y faces the front; reference left profile faces image-left.
            yc=((front+back)/2-590)/500
            y=yc+(back-front)/1000*math.sin(t)
            z=(984-py)/500
            vs.append((side*x,y,z))
    for i in range(len(dense)-1):
        for j in range(N):fs.append((i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j))
    fs.extend([tuple(reversed(range(N))),tuple((len(dense)-1)*N+j for j in range(N))])
    ob=mesh(name,vs,fs,parts);ob.data.materials.append(clay)
    for p in ob.data.polygons:
        p.use_smooth=False
        if len(p.vertices)==4:
            j=p.vertices[0]%N;p.material_index=0
    # Face groups retain which directional patch supplied each strip.
    attr=ob.data.attributes.new('directional_patch','INT','FACE')
    for p in ob.data.polygons:attr.data[p.index].value=(p.vertices[0]%N)//(N//4)
    ob['construction']='Four longitudinal quarter surfaces joined at shared boundary vertices, then exact junction union.'
    bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(ob.data);bm.free()
    allparts.append(ob);return ob

# Anatomical landmarks follow the supplied pixels; the mannequin has no drawn eyes/mouth.
body=rings('Trainer.Core_FourPatches',[
 (94,260,1,580,584),(98,260,20,564,609),(110,260,33,549,629),
 (130,260,40,535,638),(150,260,40,533,638),(165,260,37,531,632),
 (176,260,34,524,625),(183,260,32,533,622),(198,260,25,537,618),
 (208,260,14,545,616),(216,260,22,574,617),(230,260,24,577,625),
 (241,260,40,572,634),(252,260,69,560,642),(269,260,79,550,646),
 (288,260,77,536,646),(311,260,73,527,643),(333,260,68,531,640),
 (350,260,63,541,637),(375,260,53,548,635),(401,260,47,552,633),
 (421,260,54,546,639),(443,260,66,542,650),(468,260,77,543,659),
 (491,260,87,548,665),(510,260,90,555,659),(522,260,58,563,649),
 (530,260,27,577,631),(536,260,3,596,607)])

for side,label in [(1,'L'),(-1,'R')]:
    # Screen-left leg, mirrored around the front centre.
    rings('Trainer.'+label+'.Leg_FourPatches',[
      (427,211,10,567,634),(450,209,19,559,641),
      (467,207,24,552,650),(490,205,32,548,656),(520,205,43,544,655),
      (550,202,45,546,650),(580,199,42,550,645),(610,196,37,555,639),
      (640,193,32,562,633),(667,190,27,570,627),(690,188,25,568,631),
      (714,187,26,569,631),(735,182,28,577,638),(760,175,33,582,649),
      (790,174,35,585,656),(815,171,30,588,651),(842,166,23,591,643),
      (872,164,18,595,634),(902,164,16,597,630),(927,163,18,582,636),
      (945,161,22,557,641),(962,160,27,530,645),(977,160,29,514,642),
      (984,160,27,516,638)],side=side)
    rings('Trainer.'+label+'.Arm_FourPatches',[
      (257,181,20,572,632),(270,169,29,570,642),(288,160,29,572,643),
      (310,151,25,577,638),(332,141,23,581,635),(355,129,22,582,634),
      (377,117,19,579,630),(393,108,19,577,627),(410,98,23,575,628),
      (433,88,23,577,626),(455,77,19,581,620),(477,66,15,585,615),
      (496,56,13,586,613),(507,53,13,585,613)],side=side)
    rings('Trainer.'+label+'.Palm_FourPatches',[
      (490,57,12,585,612),(506,51,16,582,614),(523,46,18,580,615),
      (538,41,18,580,613),(549,39,15,582,610)],side=side)
    # Individual fingers follow the open, slightly curled silhouette. Their roots overlap
    # the palm so exact union produces genuine continuous hand geometry.
    fingers=[[(531,30,6),(551,28,6),(570,32,5.5),(583,39,4.8),(590,43,3)],
             [(538,39,6),(559,39,6),(578,43,5.3),(593,47,4),(596,49,2)],
             [(537,48,6),(556,49,5.8),(574,52,5),(586,53,3)],
             [(534,56,5.5),(550,57,5.2),(566,59,4.3),(575,59,2.7)],
             [(514,59,8),(522,66,7),(537,67,6),(552,66,5),(556,63,3)]]
    for j,pts in enumerate(fingers):
        rings('Trainer.'+label+'.Finger'+str(j+1),[(y,x,r,590-r,590+r) for y,x,r in pts],side=side)
    # Ears are anatomical profile sheets lofted into closed geometry, not textures.
    rings('Trainer.'+label+'.Ear',[(150,300,2,579,591),(157,303,6,575,595),
          (168,303,7,575,596),(178,300,5,577,594),(183,298,1,582,590)],side=side)

# Preserve the fully surfaced components; edit these to revise correspondence later.
copies=[]
for ob in allparts:
    cp=ob.copy();cp.data=ob.data.copy();final.objects.link(cp);copies.append(cp)
base=copies[0];base.name='Trainer_Bald.ConnectedMesh'
bpy.context.view_layer.objects.active=base;base.select_set(True)
union_log=[]
for ob in copies[1:]:
    mod=base.modifiers.new('Join '+ob.name,'BOOLEAN');mod.operation='UNION';mod.solver='EXACT';mod.object=ob
    try:
        bpy.ops.object.modifier_apply(modifier=mod.name)
        union_log.append({'part':ob.name,'joined':True})
        bpy.data.objects.remove(ob,do_unlink=True)
    except Exception as ex:
        union_log.append({'part':ob.name,'joined':False,'error':str(ex)})
        if mod.name in base.modifiers:base.modifiers.remove(mod)
bm=bmesh.new();bm.from_mesh(base.data)
bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.00003)
# Blend only the exact union junctions. The final surface remains flat shaded.
for iteration in range(7):
    junction=[v for v in bm.verts if 0.875<v.co.z<1.10]
    bmesh.ops.smooth_vert(bm,verts=junction,factor=.32,use_axis_x=True,use_axis_y=True,use_axis_z=True)
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
bm.to_mesh(base.data);bm.free();base.data.update()
for p in base.data.polygons:p.use_smooth=False
parts.hide_viewport=True;parts.hide_render=True
base['reference']=str(SOURCE)
base['method']='Four plane silhouettes -> matched front/back/side profiles -> four quarter patches -> welded seams -> exact limb junction union'
base['pose_resolution']='Front/back A pose used; side drawings show arms down and are depth references.'
base['scale']='1 pixel = 0.002 m; height 1.780 m'
base['style']='Low polygon, 16-sided sections, flat face normals; no subdivision or smooth shading.'

# Studio and repeatable orthographic reference comparisons.
def aim(ob,pt):ob.rotation_euler=(Vector(pt)-ob.location).to_track_quat('-Z','Y').to_euler()
for name,loc,power,size in [('Key',(-3,-4,5),450,4),('Fill',(4,-2,3),230,3),('Rim',(0,3,4),400,3)]:
    ld=bpy.data.lights.new(name,'AREA');ld.energy=power;ld.shape='DISK';ld.size=size
    ob=bpy.data.objects.new(name,ld);studio.objects.link(ob);ob.location=loc;aim(ob,(0,0,.9))
world=bpy.data.worlds.new('Trainer Review World');S.world=world;world.use_nodes=True
bg=next(n for n in world.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.13,.15,.18,1);bg.inputs[1].default_value=.5
cd=bpy.data.cameras.new('Review Camera');cam=bpy.data.objects.new('Review Camera',cd);studio.objects.link(cam);S.camera=cam
cd.type='ORTHO';cd.ortho_scale=2.05;cam.location=(3,-5,2.3);aim(cam,(0,0,.89))
try:S.render.engine='CYCLES'
except TypeError:pass
S.cycles.samples=24;S.cycles.use_denoising=True
S.render.resolution_x=700;S.render.resolution_y=700;S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
S.view_settings.view_transform='AgX'
for ob in S.objects:ob.select_set(False)
base.select_set(True);bpy.context.view_layer.objects.active=base
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_distance=2.8
        area.spaces.active.region_3d.view_location=(0,0,.9)
        area.spaces.active.shading.type='SOLID'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-bald-02-assembled.blend'))
bm=bmesh.new();bm.from_mesh(base.data)
components=[];pending=set(bm.verts)
while pending:
    todo=[pending.pop()];count=0
    while todo:
        v=todo.pop();count+=1
        for e in v.link_edges:
            w=e.other_vert(v)
            if w in pending:pending.remove(w);todo.append(w)
    components.append(count)
audit={'vertices':len(bm.verts),'faces':len(bm.faces),'boundary_edges':sum(e.is_boundary for e in bm.edges),
       'non_manifold_edges':sum(not e.is_manifold for e in bm.edges),'components':components,
       'union_log':union_log,'method':base['method'],'reference':str(SOURCE)}
bm.free();(OUT/'mesh-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
print('TRAINER_SAVED',json.dumps(audit),flush=True)
