"""Anatomy-aware local edit of the restored mesh against the original image.

Separate deformation fields for torso, limbs, hands and ears avoid the rejected
global silhouette row warp. Smooth anatomical envelopes preserve joint continuity.
Reference images and stroke meshes are immutable throughout this operation.
"""
import bpy,bmesh,numpy as np,ast,hashlib,json,math
from pathlib import Path
from mathutils import Vector,kdtree
ROOT=Path(r'F:\Git Repository\Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/02_Trainer_Bald'
base=bpy.data.objects['Trainer_Bald.ConnectedMesh']
if base.data.shape_keys:raise RuntimeError('Restart from original-reference-reset before anatomy edit.')
old=np.array([v.co[:] for v in base.data.vertices],dtype=float)
refs=[bpy.data.objects[n+'.FlatTrace'] for n in ['Front','Left','Back','Right']]
def digest(o):return hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()).hexdigest()
reference_hashes={o.name:digest(o) for o in refs}
im=next(i for i in bpy.data.images if i.name.startswith('02_trainer_bald_v2.original'))
pix=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1,:,:3].mean(axis=2)
white=pix>.90
builder=(ROOT/'Tools/Characters/build_trainer_bald_fourview.py').read_text(encoding='utf-8')
profiles={}
for node in ast.walk(ast.parse(builder)):
 if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='rings' and len(node.args)>1:
  try:rr=np.array(ast.literal_eval(node.args[1]),dtype=float)
  except Exception:continue
  label=ast.get_source_segment(builder,node.args[0])
  for key,match in [('core','Core_FourPatches'),('leg','Leg_FourPatches'),('arm','Arm_FourPatches')]:
   if match in label:profiles[key]=rr

def smoothstep(t):t=np.clip(t,0,1);return t*t*(3-2*t)
def rowbounds(py,x0,x1):
 yy=int(round(py));block=white[max(90,yy-3):min(991,yy+4),x0:x1]
 xs=np.where(block)[1]
 return (float(xs.min()+x0),float(xs.max()+x0)) if len(xs) else None
def sidetarget(py):
 l=rowbounds(py,505,680);r=rowbounds(py,1310,1490)
 if not l or not r:return None
 return np.array([(l[0]-590+1390-r[1])/2,(l[1]-590+1390-r[0])/2])/500

# Smooth each anatomical target over 9 pixels to avoid following raster/line gaps.
ys=np.arange(94.,985.)
targets=[]
for py in ys:
 vals=[sidetarget(py+d) for d in [-4,-2,0,2,4]];vals=[v for v in vals if v is not None]
 targets.append(np.mean(vals,axis=0) if vals else [np.nan,np.nan])
targets=np.array(targets)
for ax in range(2):
 good=np.isfinite(targets[:,ax]);targets[:,ax]=np.interp(ys,ys[good],targets[good,ax])
 kernel=np.array([1,2,3,4,3,2,1],dtype=float);kernel/=sum(kernel)
 targets[:,ax]=np.convolve(np.pad(targets[:,ax],3,mode='edge'),kernel,mode='valid')

parts=[]
for o in bpy.context.scene.objects:
 if o.name.startswith('Trainer.') and ('FourPatches' in o.name or '.Palm_' in o.name or '.Finger' in o.name or '.Ear' in o.name):
  if o.type=='MESH':parts.append(o)
points=[];classes=[]
for o in parts:
 kind='core' if 'Core_' in o.name else 'leg' if '.Leg_' in o.name else 'arm' if '.Arm_' in o.name else 'ear' if '.Ear' in o.name else 'hand'
 for v in o.data.vertices:points.append(v.co.copy());classes.append(kind)
kd=kdtree.KDTree(len(points))
for i,p in enumerate(points):kd.insert(p,i)
kd.balance()

def profile(kind,py):return np.array([np.interp(py,profiles[kind][:,0],profiles[kind][:,j]) for j in range(1,5)])
def change(p,kind):
 x,y,z=p;py=984-z*500;d=np.zeros(3)
 if kind in ['core','leg']:
  core=profile('core',py);leg=profile('leg',py)
  oldprof=core if kind=='core' else leg
  front,back=(oldprof[2]-590)/500,(oldprof[3]-590)/500
  # The paired chest is actual geometry in the pre-edit source. Account for
  # its anterior envelope while retaining the sternum and two breast volumes.
  if kind=='core' and 277<py<359:front-=.018*math.sin(math.pi*(py-277)/82)**1.5
  tf=float(np.interp(py,ys,targets[:,0]));tb=float(np.interp(py,ys,targets[:,1]))
  t=np.clip((y-front)/max(back-front,.02),-.08,1.08)
  proposed=tf+t*(tb-tf)
  # Local depth changes are bounded; a smooth field cannot pinch off a limb.
  d[1]=np.clip(proposed-y,-.027,.027)
  if kind=='leg':
   # Frontal anatomy: each leg is fitted to its own drawn leg, retaining its
   # thigh/knee/calf/ankle centre and radius rather than global row extrema.
   b=rowbounds(py,120,255)
   if b and py>=530:
    tc=(sum(b)/2-260)/500;tr=(b[1]-b[0])/1000
    oc=(leg[0]-260)/500;orr=leg[1]/500
    neg=-abs(x);u=(neg-oc)/max(orr,.01)
    proposed=tc+u*tr;delta=(proposed-neg)*(-1 if x>0 else 1)
    weight=smoothstep((py-525)/45)
    d[0]=np.clip(delta,-.018,.018)*weight
   # Smooth shared pelvis junction: core and upper leg retain the same field.
   if py<550:
    cf,cb=(core[2]-590)/500,(core[3]-590)/500
    ct=np.clip((y-cf)/max(cb-cf,.02),-.1,1.1)
    cd=np.clip(tf+ct*(tb-tf)-y,-.027,.027)
    w=smoothstep((py-510)/40);d[1]=cd*(1-w)+d[1]*w
  elif 330<py<515:
   radius=core[1]
   b=rowbounds(py,int(260-radius-10),int(260+radius+11))
   if b:
    tc=(sum(b)/2-260)/500;tr=(b[1]-b[0])/1000
    xx=tc+x*tr/max(radius/500,.02)
    w=smoothstep((py-330)/25)*(1-smoothstep((py-495)/20))
    d[0]=np.clip(xx-x,-.009,.009)*w
 elif kind=='arm':
  # Anatomical landmarks in the original front drawing, in source pixels.
  shift=float(np.interp(py,[257,280,310,350,390,430,475,507],[0,7,10,11,6,6,0,0]))/500
  d[0]=shift*(-1 if x>0 else 1)
  # Shoulder attachment follows the torso depth field with a gentle fade.
  if py<320:d[1]=change(p,'core')[1]*(1-smoothstep((py-270)/50))
 elif kind=='ear':
  # Ears remain attached to the skull; no global silhouette compression.
  d[1]=change(p,'core')[1]*.6
 # Hands and fingers retain their anatomical volume and existing separation.
 return d

new=old.copy();regions={}
for vi,p in enumerate(old):
 neighbours=kd.find_n(Vector(p),12)
 weights={}
 for co,idx,dist in neighbours:
  k=classes[idx];weights[k]=weights.get(k,0)+1/(dist*dist+.000012)
 total=sum(weights.values());displacement=np.zeros(3)
 for k,w in weights.items():displacement+=change(p,k)*(w/total)
 new[vi]+=displacement
 dominant=max(weights,key=weights.get);regions[vi]=dominant

# Two small relaxation passes on the displacement field, never on the source
# coordinates, blend class boundaries while preserving the original anatomy.
adj=[set() for _ in old]
for e in base.data.edges:
 a,b=e.vertices;adj[a].add(b);adj[b].add(a)
delta=new-old
for _ in range(3):
 out=delta.copy()
 for i,ns in enumerate(adj):
  if ns:out[i]=.7*delta[i]+.3*np.mean(delta[list(ns)],axis=0)
 delta=out
new=old+delta
for v,p in zip(base.data.vertices,new):v.co=p
for p in base.data.polygons:p.use_smooth=False
base.data.update()
for kind in ['core','leg','arm','hand','ear']:
 group=base.vertex_groups.get('Anatomy.'+kind) or base.vertex_groups.new(name='Anatomy.'+kind)
 ids=[i for i,k in regions.items() if k==kind]
 if ids:group.add(ids,1,'REPLACE')
base['status']='Anatomy-aware correction against restored original source. Independent locked reference frames remain unchanged.'
base['method']='Bounded local anatomical deformation; separate torso/leg/arm/hand/ear fields, blended at joints. No global row warp.'
assert reference_hashes=={o.name:digest(o) for o in refs}
bm=bmesh.new();bm.from_mesh(base.data)
audit={'source_sha256':hashlib.sha256(bytes(im.packed_file.data)).hexdigest(),
       'reference_geometry_unchanged':True,'reference_hashes':reference_hashes,
       'vertices':len(bm.verts),'faces':len(bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),
       'max_vertex_displacement_mm':round(float(np.linalg.norm(delta,axis=1).max())*1000,2),
       'mean_vertex_displacement_mm':round(float(np.linalg.norm(delta,axis=1).mean())*1000,2),
       'pending':'Visual comparison against the original PNG from four orthographic views.'}
bm.free();(OUT/'anatomical-edit-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
for o in refs:o.hide_set(False)
for o in bpy.context.scene.objects:
 if o.name.endswith('.OriginalImage'):o.hide_set(True)
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  sp=area.spaces.active;sp.shading.type='SOLID';sp.region_3d.view_location=(0,0,.89)
  sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y');sp.region_3d.view_distance=3.;sp.region_3d.view_perspective='ORTHO'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-bald-07-anatomical-correction.blend'))
print('ANATOMICAL_EDIT',audit)
