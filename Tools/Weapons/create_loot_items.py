"""Blender exterior props from user references; world OBJ and same-model RGBA icons.

Run Blender --background --threads 8 --python Tools/Weapons/create_loot_items.py.
Does not build/run the game or upload to external services.
"""
import bpy, bmesh, math, json, hashlib, shutil, sys
from pathlib import Path
from mathutils import Vector
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Items/FieldSupplies'
DEST=ROOT/'Assets/Models/Items'
for p in (OUT/'references',OUT/'renders',OUT/'review',DEST):p.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path(__file__).resolve().parent))
from png_rgba import read,write
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.unit_settings.system='METRIC'
def mat(name,color,metal=0,rough=.45):
 m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1)
 p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
 return m
olive=mat('Olive painted steel',(.13,.16,.115),.65)
edge=mat('Lid edge metal',(.19,.21,.165),.7,.32)
dark=mat('Gasket and shadows',(.025,.032,.023),.1)
plastic=mat('Clear PET',(.7,.82,.88),0,.085)
rib=mat('PET rib highlights',(.8,.88,.92),0,.1)
for m in (plastic,rib):
 p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Transmission Weight'].default_value=.85;p.inputs['IOR'].default_value=1.34
label=mat('Plain white paper label',(.8,.81,.78),0,.6)
blue=mat('Blue cap',(.015,.24,.48),.05,.38)
cloth=mat('Cotton beige gauze',(.6,.55,.37),0,.92)
cloth_edge=mat('Gauze layered edge',(.38,.35,.22),0,.95)
clip=mat('Bandage metal clip',(.3,.36,.28),.65,.5)
groups={n:[] for n in ('AmmoTin','WaterBottle','Bandage')}
current='AmmoTin'
def finish(o,name,material,bevel=0):
 o.name=name;o.data.materials.append(material);o['item']=current;groups[current].append(o)
 if bevel:
  b=o.modifiers.new('Rounded manufactured edges','BEVEL');b.width=bevel;b.segments=2
  o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return o
def box(name,loc,size,m,bevel=.001):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.scale=size
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 return finish(o,name,m,bevel)
def cylinder(name,a,b,r,m,sides=32):
 a,b=Vector(a),Vector(b)
 bpy.ops.mesh.primitive_cylinder_add(vertices=sides,radius=r,depth=(b-a).length,location=(a+b)/2)
 o=bpy.context.object;o.rotation_mode='QUATERNION';o.rotation_quaternion=Vector((0,0,1)).rotation_difference(b-a)
 for f in o.data.polygons:f.use_smooth=len(f.vertices)==4
 return finish(o,name,m)
def mesh(name,vs,fs,m):
 d=bpy.data.meshes.new(name);d.from_pydata(vs,[],fs);d.update()
 bm=bmesh.new();bm.from_mesh(d);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(d);bm.free()
 o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);return finish(o,name,m)
def lathe(name,rings,m,sides=48):
 vs=[(r*math.cos(i*math.tau/sides),r*math.sin(i*math.tau/sides),z) for z,r in rings for i in range(sides)]
 fs=[tuple(range(sides-1,-1,-1)),tuple((len(rings)-1)*sides+i for i in range(sides))]
 fs += [(j*sides+i,j*sides+(i+1)%sides,(j+1)*sides+(i+1)%sides,(j+1)*sides+i) for j in range(len(rings)-1) for i in range(sides)]
 o=mesh(name,vs,fs,m)
 for f in o.data.polygons:f.use_smooth=len(f.vertices)==4
 return o

# Rectangular ammunition tin: distinct lid lip, seal, hinges, latch and raised handle.
box('Pressed steel ammunition tin',(0,0,.115),(.29,.145,.23),olive,.004)
box('Lid gasket',(0,0,.232),(.294,.149,.004),dark,.001)
box('Overlapping lid',(0,0,.238),(.307,.157,.01),edge,.002)
box('Lid raised flat',(0,0,.244),(.285,.137,.003),olive)
for y in (-.067,.067):box('Lid folded rim',(0,y,.249),(.286,.003,.006),edge)
for x in (-.138,.138):box('Lid end rim',(x,0,.249),(.003,.136,.006),edge)
for x in (-.053,.053):
 box('Handle mounting foot',(x,0,.248),(.021,.019,.005),olive)
 cylinder('Handle hinge',(x,-.01,.253),(x,.01,.253),.003,edge)
 cylinder('Handle raised leg',(x,0,.253),(x*.85,0,.276),.003,edge)
cylinder('Carry handle',(-.045,0,.276),(.045,0,.276),.003,edge)
for y in (-.048,.048):
 cylinder('Lid hinge',(.15,y-.012,.231),(.15,y+.012,.231),.004,edge)
box('Latch backing',(-.148,0,.2),(.006,.045,.055),olive)
box('Latch strap',(-.153,0,.183),(.005,.026,.075),edge)
cylinder('Latch hinge',(-.155,-.025,.221),(-.155,.025,.221),.0035,edge)
for y in (-.021,.021):cylinder('Latch wire',(-.156,y,.151),(-.156,y,.12),.0018,edge)
cylinder('Latch lower loop',(-.156,-.021,.12),(-.156,.021,.12),.0018,edge)

current='WaterBottle'
rings=[(0,.022),(.006,.032),(.017,.035),(.038,.036)]
for z in np.arange(.04,.128,.012):rings += [(float(z),.035),(float(z+.003),.0328),(float(z+.006),.035)]
rings += [(.139,.035),(.2,.035),(.207,.034),(.215,.031),(.229,.024),(.246,.012),(.254,.011)]
lathe('Ribbed PET bottle',rings,plastic)
lathe('Blank label',[(.13,.0355),(.134,.036),(.195,.036),(.2,.0355)],label)
for z in (.043,.067,.091,.115,.205):
 lathe('Raised PET ring',[(z,.034),(z+.0015,.036),(z+.003,.034)],rib)
lathe('Neck ring',[(.252,.0125),(.255,.0125)],rib)
lathe('Blue screw cap',[(.256,.012),(.258,.013),(.278,.013),(.28,.011)],blue)
for i in range(36):
 a=i*math.tau/36
 cylinder('Cap grip ridge',(.013*math.cos(a),.013*math.sin(a),.259),(.013*math.cos(a),.013*math.sin(a),.276),.00045,blue,8)

current='Bandage'
cylinder('Rolled cotton gauze',(-.053,0,.033),(.053,0,.033),.033,cloth,64)
# Thin concentric ridges and a spiral make the exposed rolled end readable.
for end in (-.0532,.0532):
 vs=[];fs=[];segments=340
 for i in range(segments):
  t=i/(segments-1);a=t*math.tau*10;r=.003+t*.028
  for dr in (-.0005,.0005):vs.append((end,(r+dr)*math.cos(a),.033+(r+dr)*math.sin(a)))
 for i in range(segments-1):fs.append((2*i,2*i+1,2*i+3,2*i+2))
 mesh('Visible spiral layers',vs,fs,cloth_edge)
flap=box('Loose cotton tail',(.005,-.023,.053),(.086,.0015,.029),cloth,.0006);flap.rotation_euler.x=math.radians(-36)
for x in (-.007,.007):
 o=box('Retaining clip',(x,-.028,.061),(.006,.001,.015),clip,.0004);o.rotation_euler.x=math.radians(-36)
box('Clip crossbar',(0,-.031,.06),(.02,.002,.003),clip,.0004)
# Small surface weave lines on the loose tail; no unrelated printed decoration.
for i in range(17):
 x=-.035+i*.0045
 cylinder('Gauze weave',(x,-.029,.052),(x,-.015,.069),.00017,cloth_edge,6)

scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.35,.38,.42,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.5
for name,loc,power,size in [('Key',(.4,-.5,.8),18,.6),('Rim',(-.4,.4,.6),22,.5),('Fill',(.4,.2,.3),5,.3)]:
 d=bpy.data.lights.new(name,'AREA');d.energy=power;d.size=size;o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=loc
 o.rotation_euler=(Vector((0,0,.1))-o.location).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.objects.new('ReviewCamera',bpy.data.cameras.new('ReviewCamera'));scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO'
scene.render.engine='CYCLES';scene.cycles.samples=32;scene.cycles.use_denoising=True
scene.render.film_transparent=True;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX'
def render(name,item,width=800,height=800):
 for group,objects in groups.items():
  for o in objects:o.hide_render=group!=item
 target=Vector((0,0,.14 if item=='WaterBottle' else .13 if item=='AmmoTin' else .034))
 cam.location=target+Vector((-.42,-.65,.32));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
 cam.data.ortho_scale=.43 if item=='AmmoTin' else .34 if item=='WaterBottle' else .15
 scene.render.resolution_x=width;scene.render.resolution_y=height;scene.render.filepath=str(OUT/'renders'/f'{name}.png');bpy.ops.render.render(write_still=True)
for item in groups:render(item,item)
for objects in groups.values():
 for o in objects:o.hide_render=False
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'FieldSupplies.blend'))
materials=sorted({o.data.materials[0].name for objects in groups.values() for o in objects})
palette=np.full((32,len(materials)*32,4),255,dtype=np.uint8)
for i,name in enumerate(materials):
 rgb=np.array(bpy.data.materials[name].diffuse_color[:3]);rgb=np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)
 palette[:,i*32:(i+1)*32,:3]=np.rint(rgb*255).astype(np.uint8)
write(DEST/'SupplyPalette.png',palette)
deps=bpy.context.evaluated_depsgraph_get();report={'source':'Assets/ArtSource/Items/FieldSupplies/FieldSupplies.blend','items':{},'paid_service':False,'game_build_run':False}
export_groups=dict(groups)
export_groups['WaterBottle']=[o for o in groups['WaterBottle'] if o.data.materials[0] not in (plastic,rib)]
export_groups['WaterBottleShell']=[o for o in groups['WaterBottle'] if o.data.materials[0] in (plastic,rib)]
for name,objects in export_groups.items():
 lines=[f'vt {(i+.5)/len(materials):.8f} 0.5' for i in range(len(materials))];vi=ni=count=0;points=[]
 for o in objects:
  ev=o.evaluated_get(deps);d=ev.to_mesh();d.calc_loop_triangles();lines.append('o '+o.name.replace(' ','_'))
  for v in d.vertices:
   p=ev.matrix_world@v.co;p=Vector((p.x,p.z-.2,p.y));points.append(tuple(p));lines.append(f'v {p.x:.8f} {p.y:.8f} {p.z:.8f}')
  normalmat=ev.matrix_world.to_3x3().inverted().transposed()
  for tri in d.loop_triangles:
   a,b,c=(d.vertices[i].co for i in tri.vertices);geo=(b-a).cross(c-a)
   if geo.length_squared<1e-24:continue
   uv=materials.index(d.materials[d.polygons[tri.polygon_index].material_index].name)+1;face=[]
   # Axis exchange has negative determinant: reverse triangle winding as well.
   for li in reversed(tri.loops):
    n=d.corner_normals[li].vector
    if n.length_squared<.1:n=geo.normalized()
    n=normalmat@n;n=Vector((n.x,n.z,n.y)).normalized();ni+=1
    lines.append(f'vn {n.x:.8f} {n.y:.8f} {n.z:.8f}');face.append(f'{vi+d.loops[li].vertex_index+1}/{uv}/{ni}')
   lines.append('f '+' '.join(face));count+=1
  vi+=len(d.vertices);ev.to_mesh_clear()
 assert np.isfinite(points).all()
 (DEST/f'{name}.obj').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 report['items'][name]={'triangles':count,'bounds':[np.min(points,axis=0).tolist(),np.max(points,axis=0).tolist()]}

# Keep firearm source/UV colors; bake a lying-on-side drop pose into new OBJ files.
def world_weapon(name,files,scale=1,attachment=None):
 records=[];points=[];nv=nt=nn=0
 for file in files:
  vs=ts=ns=0
  for line in (ROOT/'Assets/Models/Weapons'/file).read_text().splitlines():
   bits=line.split()
   if not bits:continue
   if bits[0]=='v':
    x,y,z=map(float,bits[1:4]);p=np.array([-y,x,z])*scale;points.append(p);records.append(('v',p));vs+=1
   elif bits[0]=='vn':
    x,y,z=map(float,bits[1:4]);records.append(('vn',f'vn {-y:.8f} {x:.8f} {z:.8f}'));ns+=1
   elif bits[0]=='vt':records.append(('line',line));ts+=1
   elif bits[0]=='f':
    face=[]
    for token in bits[1:]:
     fields=token.split('/');offsets=(nv,nt,nn)
     face.append('/'.join(str(int(v)+offsets[i]) if v else '' for i,v in enumerate(fields)))
    records.append(('line','f '+' '.join(face)))
  nv+=vs;nt+=ts;nn+=ns
 bounds=np.array(points);low=bounds.min(0);high=bounds.max(0)
 shift=np.array([-(low[0]+high[0])/2,-.2-low[1],-(low[2]+high[2])/2]) if attachment is None else attachment
 lines=[]
 for kind,value in records:
  if kind=='v':
   p=value+shift;lines.append(f'v {p[0]:.8f} {p[1]:.8f} {p[2]:.8f}')
  else:lines.append(value)
 # Quantization can collapse tiny pre-existing bevel triangles in firearm sources.
 positions=[np.array(list(map(float,line.split()[1:4]))) for line in lines if line.startswith('v ')]
 clean=[];omitted=0
 for line in lines:
  if line.startswith('f '):
   a,b,c=(positions[int(token.split('/')[0])-1] for token in line.split()[1:])
   if np.linalg.norm(np.cross(b-a,c-a))<=1e-14:
    omitted+=1;continue
  clean.append(line)
 (DEST/f'{name}.obj').write_text('\n'.join(clean)+'\n',encoding='utf-8')
 report['items'][name]={'bounds':[(low+shift).tolist(),(high+shift).tolist()],'source':files,'collapsed_triangles_omitted':omitted}
 return shift
for weapon,bodyfiles,magfile,scale in [('Rifle',['Rifle.obj','Bolt.obj'],'Magazine.obj',.943/1.070),('Pistol',['Pistol.obj','PistolSlide.obj'],'PistolMagazine.obj',1)]:
 # Compute transform using the complete assembly so magazine floorplate contacts ground.
 shift=world_weapon('World'+weapon,bodyfiles+[magfile],scale)
 world_weapon('World'+weapon,bodyfiles,scale,shift)
 world_weapon('World'+weapon+'InsertedMagazine',[magfile],scale,shift)
 world_weapon('World'+('Magazine' if weapon=='Rifle' else 'PistolMagazine'),[magfile],scale)

atlaspath=ROOT/'Assets/UI/items.png';archive=ROOT/'Assets/_Archive/Items/BeforeFieldSupplies-2026-11-21';archive.mkdir(parents=True,exist_ok=True)
if not (archive/'items.png').exists():shutil.copy2(atlaspath,archive/'items.png')
atlas=read(atlaspath);before=atlas.copy();h,w=atlas.shape[:2];mask=np.zeros((h,w),bool)
for cell,item in ((0,'Bandage'),(1,'WaterBottle'),(2,'AmmoTin')):
 l=cell*w//4;r=(cell+1)*w//4;b=h//4
 render('inventory-'+item,item,r-l,b);pixels=read(OUT/'renders'/f'inventory-{item}.png');pixels[pixels[:,:,3]==0,:3]=0
 ys,xs=np.nonzero(pixels[:,:,3]>8);assert xs.min()>1 and xs.max()<r-l-2 and ys.min()>1 and ys.max()<b-2
 atlas[:b,l:r]=pixels;mask[:b,l:r]=True
assert np.array_equal(atlas[~mask],before[~mask]);write(atlaspath,atlas)
refs=['66f88e10-b64b-489f-9549-ebd204abf568','6e3deb93-5ce3-4b78-be5b-c402d159fae0','5b16170a-f7f8-4702-b46e-c79e3770b321']
for item,id in zip(('AmmoTin','WaterBottle','Bandage'),refs):
 dest=OUT/'references'/f'{item}.jpg'
 if not dest.exists():shutil.copy2(f'C:/Users/kys10/AppData/Local/Temp/codex-clipboard-{id}.jpg',dest)
report['atlas']={'cells':[0,1,2],'other_pixels_unchanged':True,'source':'Direct transparent Cycles renders of exported source geometry'}
report['files']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in DEST.iterdir() if p.suffix in ('.obj','.png')}
report['reference_rights']='User supplied photographs; underlying image/design rights unverified'
header=['#pragma once','#include "../Inventory/Inventory.h"','#include <glm/glm.hpp>',
        '// Generated by Tools/Weapons/create_loot_items.py; metres relative to legacy drop center.',
        'namespace LootGeometry {','struct Bounds { glm::vec3 min, max; };',
        'inline Bounds For(ItemType type) { switch(type) {']
for type,name in [('Ammo','AmmoTin'),('Water','WaterBottle'),('Bandage','Bandage'),('Rifle','WorldRifle'),('Magazine','WorldMagazine'),('Pistol','WorldPistol'),('PistolMagazine','WorldPistolMagazine')]:
 low,high=np.array(report['items'][name]['bounds'])
 if type in ('Rifle','Pistol'):
  a,b=np.array(report['items'][name+'InsertedMagazine']['bounds']);low=np.minimum(low,a);high=np.maximum(high,b)
 if type=='Water':
  a,b=np.array(report['items']['WaterBottleShell']['bounds']);low=np.minimum(low,a);high=np.maximum(high,b)
 # Slightly expand selection/collision bounds to cover OBJ rounding and thin surfaces.
 low-=.001;high+=.001
 def vec(v):return '{'+','.join(f'{x:.6f}f' for x in v)+'}'
 header.append(f'case ItemType::{type}: return {{{vec(low)},{vec(high)}}};')
header += ['default: return {glm::vec3(-.2f),glm::vec3(.2f)};','}}','}']
(ROOT/'Project_Tarkov/src/Game/Combat/LootGeometry.h').write_text('\n'.join(header)+'\n',encoding='utf-8')
report['limitations']=['PET uses separate alpha-blended shell at runtime; no physical refraction','No game build/tests/run','Source visual acceptance pending']
(OUT/'provenance.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('FIELD_SUPPLIES_COMPLETE',json.dumps(report))
