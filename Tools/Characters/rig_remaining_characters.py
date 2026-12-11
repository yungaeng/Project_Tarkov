"""Stage compatible rigs, actual-surface wardrobe and TKCHAR08 for remaining roles.

Authoring files, medic/trainer packages and the common rig are protected. Runtime
installation is a separate step after saved-file pose and clothing inspection.
"""
import bpy,bmesh,numpy as np,math,json,hashlib,struct,sys,shutil,ast,textwrap
from pathlib import Path
from collections import Counter
from mathutils import Vector,Matrix,kdtree
ROOT=Path(r'F:/Git Repository/Project_Tarkov');NAME=CHARACTER
OUT=ROOT/'Assets/ArtSource/Characters/RemainingCharactersFinal20261211'/NAME
STAGE=OUT/'Runtime';STAGE.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT/'Tools/Characters'))
from audit_six_head_runtime import load_mesh
from export_six_head_runtime import png_palette
audit=json.loads((OUT/'construction-audit.json').read_text(encoding='utf-8'));C=audit['retarget_config'];ROLE=C['role']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def geom(o):return hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()).hexdigest()
protected={str(p):sha(p) for role in ('CombatMedic','FitnessTrainer') for p in (ROOT/'Assets/Models/Player'/role).iterdir() if p.is_file()}
rigsha=sha(ROOT/'Assets/Models/Player/humanoid.rig')
with bpy.data.libraries.load(str(OUT/(NAME.lower()+'-fourview-work.blend')),link=False) as (src,dst):dst.scenes=src.scenes
S=dst.scenes[0];S.name=NAME+' | Rig and fitted wardrobe'
author=next(c for c in S.collection.children if 'Separate body' in c.name)
body=next(o for o in author.objects if '.Body' in o.name);head=next(o for o in author.objects if '.Head' in o.name);hair=next(o for o in author.objects if '.Hair' in o.name)
source_hashes={o.name:geom(o) for o in (body,head,hair)}
reference_hashes={o.name:geom(o) for o in S.objects if o.type=='MESH' and o not in (body,head,hair)}
with bpy.data.libraries.load(str(ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Hair/medic-final-for-rigging.blend'),link=False) as (src,dst):dst.objects=['Medic.Body','Medic.Head']
source,source_head=dst.objects
oldj,oldv,oldix=load_mesh(ROOT/'Assets/Models/Player'/ROLE/'character.mesh');names=[j['name'] for j in oldj];ids={n:i for i,n in enumerate(names)}
medic_joints,_,_=load_mesh(ROOT/'Assets/Models/Player/CombatMedic/character.mesh')
assert [j['name'] for j in oldj[:66]]==[j['name'] for j in medic_joints[:66]]
for j in medic_joints[66:]:
 if j['name'] not in names:
  parent_name=medic_joints[j['parent']]['name'] if j['parent']>=0 else None
  oldj.append(dict(name=j['name'],pos=j['pos'].copy(),parent=names.index(parent_name) if parent_name else -1));names.append(j['name'])
ids={n:i for i,n in enumerate(names)}
def game(p):return Vector((p.x*100,p.z*100,-p.y*100))
def native(p):return Vector((p.x*.01,-p.z*.01,p.y*.01))
def blend(a,b,x):
 t=max(0,min(1,(x-a)/(b-a)));return t*t*(3-2*t)
def normalized(w):
 p=sorted(((n,v) for n,v in w.items() if v>1e-8),key=lambda p:-p[1])[:4];s=sum(v for _,v in p)
 assert s>0;return {n:v/s for n,v in p}
def mix(a,b,t):return normalized({n:a.get(n,0)*(1-t)+b.get(n,0)*t for n in a.keys()|b.keys()})
# Reuse the accepted medic's anatomical finger correspondences on identical
# source connectivity, before applying the target's continuous deformation.
original=(ROOT/'Tools/Characters/rig_projected_medic.py').read_text(encoding='utf-8')
start=original.index("    A={'RootNode'");end=original.index('    transforms={n:',start)
exec(textwrap.dedent(original[start:end]),globals())
A0={n:p.copy() for n,p in A.items()};source_fingers={k:[p.copy() for p in ps] for k,ps in finger_segments.items()}
start=original.index('    def anatomy(');end=original.index('    bodyT=[',start)
exec(textwrap.dedent(original[start:end]),globals())
BW=[w.copy() for w in bw]
retarget=np.load(OUT/'anatomical-retarget.npz');orig=retarget['source_vertices'];target=np.array([v.co[:] for v in body.data.vertices])
orighead=np.array([v.co[:] for v in source_head.data.vertices]);targethead=np.array([v.co[:] for v in head.data.vertices])
assert len(orig)==len(target) and len(orighead)==len(targethead)
base=np.concatenate([orig,orighead]);dest=np.concatenate([target,targethead]);disp=dest-base
tree=kdtree.KDTree(len(base))
for i,p in enumerate(base):tree.insert(p,i)
tree.balance()
def mapjoint(p):
 hits=tree.find_n(p,12);weights=np.array([1/max(d,.008)**2 for q,i,d in hits]);weights/=weights.sum()
 return Vector(p)+Vector(sum((disp[i]*w for (q,i,d),w in zip(hits,weights)),np.zeros(3)))
A={n:mapjoint(p) for n,p in A0.items()};A['RootNode']=Vector((0,0,0))
def handmap(p,sign):
 q=Vector((p.x*sign,p.y,p.z))-Vector((.333,.026,.973));u,v,b=C['hand_scale'];D=Vector((.40,0,-math.sqrt(.84)));U=Vector((math.sqrt(.84),0,.40))
 q=Vector(C['wrist'])+U*(q.x*u)+D*(-q.z*v)+Vector((0,q.y*b,0));q.x*=sign;return q
for side,sign in [('Left',1),('Right',-1)]:
 for suffix,key in [('Arm','shoulder'),('ForeArm','elbow'),('Hand','wrist')]:
  p=Vector(C[key]);p.x*=sign;A[side+suffix]=p
 for n,p in A0.items():
  if n.startswith(side+'Hand') and n!=side+'Hand':A[n]=handmap(p,sign)
 top=max(v.co.z for v in head.data.vertices);lowest=min(v.co.z for v in hair.data.vertices)
 for k,z in [('01',top-.08),('02',max(lowest+.045,top-.25))]:
  n='Hair.side.'+('L' if sign>0 else 'R')+'.'+k
  if n in A:A[n]=Vector((sign*.105,.025,z))
for k in range(1,5):
 n='Hair.tail.%02d'%k
 if n in A:A[n]=Vector((0,.11,top-.025-(top-lowest-.05)*(k-1)/3))
transforms={n:Matrix.Identity(4) for n in names}
for side,sign in [('Left',1),('Right',-1)]:
 arm,elbow,wrist=[A[side+s] for s in ['Arm','ForeArm','Hand']];d=elbow-arm;angle=math.atan2(d.z,abs(d.x))*sign
 upper=Matrix.Translation(arm)@Matrix.Rotation(angle,4,'Y')@Matrix.Translation(-arm)
 e=upper@elbow;d=wrist-elbow;angle=math.atan2(d.z,abs(d.x))*sign
 lower=Matrix.Translation(e)@Matrix.Rotation(angle,4,'Y')@Matrix.Translation(-elbow)
 transforms[side+'Arm']=upper
 for n in names:
  if n.startswith(side+'ForeArm') or n.startswith(side+'Hand'):transforms[n]=lower
T={n:transforms[n]@p for n,p in A.items()}
bodyT=[sum((transforms[n]@v.co*w for n,w in BW[v.index].items()),Vector()) for v in body.data.vertices]
def hairweights(p):
 if NAME!='Engineer':return {'Head':1.}
 if p.z>top-.07:return {'Head':1.}
 side='L' if p.x>=0 else 'R';a='Hair.side.'+side+'.01';b='Hair.side.'+side+'.02'
 if a not in ids or b not in ids:return {'Head':1.}
 t=1-blend(A[b].z,A[a].z,p.z);return mix({'Head':1.},mix({a:1},{b:1},t),1-blend(top-.20,top-.05,p.z))
# Common bind axes and hierarchy are read verbatim, with target bind positions.
nodes=[];globals_bind=[]
for line in (ROOT/'Assets/Models/Player/humanoid.rig').read_text().splitlines()[1:]:
 v=line.split();m=Matrix([[float(x) for x in v[2+i:6+i]] for i in range(0,16,4)]);parent=int(v[1]);nodes.append((v[0],parent,m));globals_bind.append((globals_bind[parent] if parent>=0 else Matrix.Identity(4))@m)
rotations={}
for i,n in enumerate(names):rotations[n]=globals_bind[i].to_3x3().normalized() if i<len(globals_bind) else rotations[names[oldj[i]['parent']]]
col=bpy.data.collections.new(ROLE+' | Runtime rig and clothing');S.collection.children.link(col)
native_objects=[];records=[];object_records=[]
skin_colors=[];skin_slots={}
def shadercolor(mat):
 node=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if mat.use_nodes else None
 return list(node.inputs['Base Color'].default_value if node else mat.diffuse_color)
def make_native(label,coords,faces,weights,tag,mats):
 me=bpy.data.meshes.new(ROLE+'.'+label);me.from_pydata(coords,[],faces);me.update();o=bpy.data.objects.new(me.name,me);col.objects.link(o);o['garment']=tag;o['role']=ROLE
 for m in mats:me.materials.append(m)
 for n in names:o.vertex_groups.new(name=n)
 for i,w in enumerate(weights):
  for n,value in w.items():o.vertex_groups[ids[n]].add([i],value,'REPLACE')
 native_objects.append(o);return o
for label,src,coords,weights in [('Body',body,bodyT,BW),('Head',head,[v.co.copy() for v in head.data.vertices],[{'Head':1.} for v in head.data.vertices]),('Hair',hair,[v.co.copy() for v in hair.data.vertices],[hairweights(v.co) for v in hair.data.vertices])]:
 src.data.calc_loop_triangles();o=make_native(label,coords,[tuple(f.vertices) for f in src.data.loop_triangles],weights,0,list(src.data.materials));start=len(records)
 for tri in src.data.loop_triangles:
  mat=src.data.materials[tri.material_index];key=mat.name
  if key not in skin_slots:skin_slots[key]=len(skin_colors);skin_colors.append(shadercolor(mat))
  a,b,c=[coords[i] for i in tri.vertices];normal=(b-a).cross(c-a)
  if normal.length<1e-10:continue
  normal.normalize()
  for i in tri.vertices:
   w=normalized(weights[i]);pairs=list(w.items());js=[ids[n] for n,_ in pairs]+[0]*(4-len(pairs));ws=[w for _,w in pairs]+[0.]*(4-len(pairs))
   records.append([*game(coords[i]),normal.x,normal.z,-normal.y,skin_slots[key],.5,*js,*ws,0])
 object_records.append({'source':src.name,'native':o.name,'triangles':(len(records)-start)//3})
for v in records:v[6]=(v[6]+.5)/len(skin_colors)
png_palette(STAGE/'character.png',skin_colors)
shutil.copy2(ROOT/'Assets/Models/Player'/ROLE/'equipment.png',STAGE/'equipment.png')
slots={1:0,2:1,3:2,4:3,6:4,7:5,8:6,10:7}
equipcolors=[(.15,.21,.12),(.12,.16,.10),(.035,.045,.055),(.028,.032,.04),(.09,.12,.065),(.11,.15,.075),(.018,.022,.017),(.055,.065,.075)]
if NAME=='Merchant':equipcolors[0]=(.025,.04,.065);equipcolors[1]=(.09,.065,.045)
equipmats={}
for tag,slot in slots.items():
 m=bpy.data.materials.new(ROLE+'.Equipment.'+str(tag));m.use_nodes=True;m.diffuse_color=(*equipcolors[slot],1)
 bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Base Color'].default_value=m.diffuse_color;bs.inputs['Roughness'].default_value=.8;equipmats[tag]=m
def clip(poly,distance):
 out=[]
 for a,b in zip(poly,poly[1:]+poly[:1]):
  da,db=distance(a[3]),distance(b[3])
  if da>=-1e-8:out.append(a)
  if (da>=0)!=(db>=0):
   t=da/(da-db);out.append((a[0].lerp(b[0],t),a[1].lerp(b[1],t).normalized(),mix(a[2],b[2],t),a[3].lerp(b[3],t)))
 return out
def garment(tag,triangles,offset,thickness=.002):
 coords=[];ws=[];faces=[];norms=[];lookup={}
 def vertex(p,n,w):
  p=p+n*offset;p.z=max(p.z,.001);key=tuple(round(x,6) for x in p)
  if key not in lookup:lookup[key]=len(coords);coords.append(p);ws.append(w.copy());norms.append(n)
  return lookup[key]
 for poly in triangles:
  for j in range(1,len(poly)-1):
   pp=[poly[i] for i in (0,j,j+1)]
   if (pp[1][0]-pp[0][0]).cross(pp[2][0]-pp[0][0]).length<1e-10:continue
   f=tuple(vertex(p,n,w) for p,n,w,design in pp)
   if len(set(f))==3:faces.append(f)
 faces=list(dict.fromkeys(faces));n=len(coords);ec=Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]))
 inner=[p-no*thickness for p,no in zip(coords[:],norms)]
 for p in inner:p.z=max(p.z,.001)
 coords.extend(inner);ws.extend(w.copy() for w in ws[:]);frontfaces=faces[:];faces.extend(tuple(v+n for v in reversed(f)) for f in frontfaces)
 for f in frontfaces:
  for a,b in zip(f,f[1:]+f[:1]):
   if ec[tuple(sorted((a,b)))]==1:faces.append((a,b,b+n,a+n))
 if not faces:return
 o=make_native('Garment.'+str(tag),coords,faces,ws,tag,[equipmats[tag]]);o.hide_render=tag not in (1,2,8)
 uv=o.data.uv_layers.new()
 for l in o.data.loops:uv.data[l.index].uv=((slots[tag]+.5)/8,.5)
 o.data.calc_loop_triangles()
 for tri in o.data.loop_triangles:
  a,b,c=[coords[i] for i in tri.vertices];normal=(b-a).cross(c-a)
  if normal.length<1e-10:continue
  normal.normalize()
  for i in tri.vertices:
   pairs=list(normalized(ws[i]).items());js=[ids[n] for n,_ in pairs]+[0]*(4-len(pairs));weights=[v for _,v in pairs]+[0.]*(4-len(pairs))
   records.append([*game(coords[i]),normal.x,normal.z,-normal.y,(slots[tag]+.5)/8,.5,*js,*weights,tag])
# Each clothing panel is clipped from the exact exported T-pose skin triangles.
# Design coordinates remain in the accepted anatomical source, while positions
# and skin weights follow the new target surface.
body_native=native_objects[0];body_native.data.calc_loop_triangles()
normals=[v.normal.copy() for v in body_native.data.vertices];surface=[]
for tri in body_native.data.loop_triangles:
 kinds=Counter(anatomy(source.data.vertices[i].co) for i in tri.vertices);kind=kinds.most_common(1)[0][0]
 poly=[(bodyT[i],normals[i],BW[i],game(source.data.vertices[i].co)) for i in tri.vertices];surface.append((kind,poly))
rules={1:({'core','arm'},102.,144.,.006),2:({'core','leg'},12.,107.,.007),6:({'core'},104.,141.,.018),8:({'leg'},0.,25.,.011),10:({'core','leg'},80.,107.,.007)}
if NAME=='Merchant':rules.pop(6)
for tag,(allowed,lo,hi,offset) in rules.items():
 polygons=[]
 for kind,poly in surface:
  if kind not in allowed:continue
  p=clip(clip(poly,lambda p:p.y-lo),lambda p:hi-p.y)
  if p:polygons.append(p)
 garment(tag,polygons,offset)
if NAME=='Engineer':
 pattern=(ROOT/'Tools/Characters/repair_medic_underwear.py').read_text(encoding='utf-8');start=pattern.index('    bra=[');end=pattern.index('    def design_coordinate',start);exec(textwrap.dedent(pattern[start:end]),globals())
 for tag,domains in [(3,bra),(4,thong)]:
  polys=[]
  for kind,poly in surface:
   if kind not in ('core','leg'):continue
   for domain in domains:
    for sign in (-1,1):
     p=clip(poly,lambda p:sign*p.x)
     for plane in [lambda p:14.-abs(p.x),lambda p:p.y-(123. if tag==3 else 90.5),lambda p:(146.5 if tag==3 else 109.)-p.y]+domain:
      if p:p=clip(p,plane)
     if p:polys.append(p)
  garment(tag,polys,.0045)
else:
 polys=[]
 for kind,poly in surface:
  if kind not in ('core','leg'):continue
  p=clip(clip(poly,lambda p:p.y-86.),lambda p:107.-p.y)
  if p:polys.append(p)
 garment(4,polys,.0045)
if NAME!='Merchant':
 # Closed cranial shell, sized to crown hair rather than the face/nose.
 crown=[v.co for v in hair.data.vertices if v.co.z>top-.10];cx=0;cy=(min(v.y for v in crown)+max(v.y for v in crown))/2
 hx=max(abs(v.x) for v in crown)+.010;hy=(max(v.y for v in crown)-min(v.y for v in crown))/2+.010;hz=max(v.z for v in crown);cz=hz-.110;helmet_rz=.145
 factor=max([math.sqrt(((v.x/hx)**2+((v.y-cy)/hy)**2)/max(.05,1-((v.z-cz)/helmet_rz)**2)) for v in crown if v.z>=cz]+[1.])*1.03
 hx*=factor;hy*=factor
 N=32;R=7;vs=[];fs=[]
 for inner in (False,True):
  d=.004 if inner else 0.;start=len(vs);vs.append(Vector((cx,cy,cz+helmet_rz-d)))
  for k in range(1,R+1):
   a=1.68*k/R
   for j in range(N):
    t=math.tau*j/N;vs.append(Vector(((hx-d)*math.sin(a)*math.cos(t),cy+(hy-d)*math.sin(a)*math.sin(t),cz+(helmet_rz-d)*math.cos(a))))
  for j in range(N):fs.append((start,start+1+j,start+1+(j+1)%N))
  for k in range(R-1):
   a=start+1+k*N;b=a+N
   for j in range(N):q=(j+1)%N;fs.extend([(a+j,b+j,b+q),(a+j,b+q,a+q)])
  if inner:
   count=N+(R-1)*N*2;fs[-count:]=[tuple(reversed(f)) for f in fs[-count:]]
 count=1+R*N;a=1+(R-1)*N;b=a+count
 for j in range(N):q=(j+1)%N;fs.extend([(a+j,a+q,b+q),(a+j,b+q,b+j)])
 o=make_native('Garment.7',vs,fs,[{'Head':1.} for _ in vs],7,[equipmats[7]]);o.hide_render=True;uv=o.data.uv_layers.new()
 for l in o.data.loops:uv.data[l.index].uv=(5.5/8,.5)
 o.data.calc_loop_triangles()
 for tri in o.data.loop_triangles:
  a,b,c=[vs[i] for i in tri.vertices];normal=(b-a).cross(c-a).normalized()
  for i in tri.vertices:records.append([*game(vs[i]),normal.x,normal.z,-normal.y,5.5/8,.5,ids['Head'],0,0,0,1.,0.,0.,0.,7])
# Build an editable armature with the identical bind axes used by the runtime.
arm=bpy.data.armatures.new(ROLE+'.Humanoid');rig=bpy.data.objects.new(ROLE+'.Rig',arm);col.objects.link(rig);rig['role']=ROLE;rig.show_in_front=True
previous_scene=bpy.context.window.scene
try:
 bpy.context.window.scene=S
 for o in S.objects:o.select_set(False)
 rig.select_set(True);bpy.context.view_layer.objects.active=rig;bpy.ops.object.mode_set(mode='EDIT');basis=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
 for i,n in enumerate(names):
  eb=arm.edit_bones.new(n);m=(basis@rotations[n]).to_4x4();m.translation=T[n];eb.head=T[n];eb.tail=T[n]+m.to_3x3().col[1]*.035;eb.matrix=m;eb.length=.035
  if oldj[i]['parent']>=0:eb.parent=arm.edit_bones[names[oldj[i]['parent']]]
 bpy.ops.object.mode_set(mode='OBJECT')
finally:
 if bpy.context.object and bpy.context.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
 bpy.context.window.scene=previous_scene
for o in native_objects:
 o.parent=rig;mod=o.modifiers.new('Humanoid skin','ARMATURE');mod.object=rig
 o.hide_set(o.hide_render,view_layer=S.view_layers[0])
author.hide_render=True;author.hide_viewport=True
raw=bytearray(b'TKCHAR08'+struct.pack('<III',len(names),len(records),len(records)))
for i,n in enumerate(names):
 s=n.encode('ascii');raw+=struct.pack('<I',len(s))+s+struct.pack('<3fi',*game(T[n]),oldj[i]['parent'])
for v in records:raw+=struct.pack('<8f4I4fI',*v)
raw+=struct.pack('<'+'I'*len(records),*range(len(records)))
(STAGE/'character.mesh').write_bytes(raw);load_mesh(STAGE/'character.mesh')
hair_first=next((i for i,n in enumerate(names) if n.startswith('Hair.')),len(names))
(STAGE/'surface.coverage').write_text('TKSHELL2 '+str(int(NAME!='Engineer'))+' 25 12 '+' '.join(str(ids[n]) for n in ('Head','Neck','LeftUpLeg','RightUpLeg'))+' '+str(hair_first)+' 0\n',encoding='ascii')
assert all(sha(Path(p))==h for p,h in protected.items());assert sha(ROOT/'Assets/Models/Player/humanoid.rig')==rigsha
assert all(geom(bpy.data.objects[n])==h for n,h in source_hashes.items());assert all(geom(bpy.data.objects[n])==h for n,h in reference_hashes.items())
manifest={'name':NAME,'role':ROLE,'staged_runtime':str(STAGE),'source_native':NAME.lower()+'-fourview-work.blend','rigged_native':NAME.lower()+'-rigged.blend','rig_object':rig.name,'native_objects':[o.name for o in native_objects],'source_objects':[o.name for o in (body,head,hair)],'objects':object_records,'joints':len(names),'vertices':len(records),'triangles':len(records)//3,'garment_triangles':{str(k):v//3 for k,v in Counter(v[16] for v in records).items()},'source_geometry_unchanged':True,'reference_geometry_unchanged':True,'common_rig_unchanged':True,'medic_trainer_unchanged':True,'runtime_installed':False,'source_geometry_hashes':source_hashes,'reference_geometry_hashes':reference_hashes,'common_rig_sha256':rigsha,'protected_runtime_hashes':protected,'sha256':sha(STAGE/'character.mesh'),'pose_check_pending':True}
(OUT/'runtime-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
bpy.data.libraries.write(str(OUT/(NAME.lower()+'-rigged.blend')),{S},fake_user=True,compress=True)
print('STAGED_RIG_WARDROBE',ROLE,manifest['garment_triangles'],flush=True)
