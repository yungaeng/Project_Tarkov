"""Stable anatomical retarget for the three remaining turnaround characters.

Transfers continuous section fields, with affine hands and bone-segment arm
frames. Never maps individual fingers to unrelated silhouette intervals.
Writes isolated scenes without changing the user's open Blender document.
"""
import bpy,bmesh,numpy as np,json,math,hashlib,ast
from pathlib import Path
from mathutils import Vector,Matrix
ROOT=Path(r'F:/Git Repository/Project_Tarkov');NAME=CHARACTER
BASE=ROOT/'Assets/ArtSource/Characters/RemainingFourView20261211'/NAME
OUT=ROOT/'Assets/ArtSource/Characters/RemainingCharactersFinal20261211'/NAME;OUT.mkdir(parents=True,exist_ok=True)
C={
 'Engineer':dict(role='FacilitiesEngineer',floor=996,body='01_engineer_bald_v2.png',hair='01_engineer_hair_v2.png',full='01_engineer_v2.png',hscale=950.,anchor=1705.,
  y=[55,195,230,280,378,448,505,684,940,996],shoulder=(.140,.020,1.367),elbow=(.235,.020,1.156),wrist=(.315,.020,.920),hand_scale=(.90,.90,.85),arm_scale=.91,head_scale=(.98,.96,1.00),headtop=1.7118,
  hviews=[('Front',0,545,290),('Left',545,1100,805),('Back',1100,1625,1358),('Right',1625,2172,1908)]),
 'Merchant':dict(role='GoldenMerchant',floor=984,body='03_merchant_bald_v2.png',hair='03_merchant_hair_v2.png',full='03_merchant.png',hscale=1700.,anchor=3050.,
  y=[70,196,225,285,405,470,522,685,930,984],shoulder=(.192,.012,1.355),elbow=(.265,.020,1.153),wrist=(.350,.020,.893),hand_scale=(1.05,1.05,1.05),arm_scale=1.12,head_scale=(.95,1.00,.97),headtop=1.662,
  hviews=[('Front',0,540,286),('Left',540,1090,810),('Back',1090,1620,1358),('Right',1620,2172,1908)]),
 'Survivor':dict(role='KoreanSurvivor',floor=984,body='05_survivor.png',hair='05_survivor_hair_v2.png',full='05_survivor.png',hscale=1850.,anchor=3380.,
  y=[24,147,180,240,360,430,510,680,930,984],shoulder=(.168,.012,1.418),elbow=(.255,.020,1.160),wrist=(.360,.020,.940),hand_scale=(.95,1.02,.95),arm_scale=1.00,head_scale=(1.,1.,1.),headtop=1.748,
  hviews=[('Front',0,545,280),('Left',545,1100,815),('Back',1100,1620,1360),('Right',1620,2172,1905)]),
}[NAME]
audit=json.loads((BASE/'construction-audit.json').read_text(encoding='utf-8'))
sourcefile=(ROOT/'Assets/ArtSource/Characters/SurvivorHairRebuild20261211/survivor-hair-rebuilt.blend') if NAME=='Survivor' else BASE/(NAME.lower()+'-source-cell-construction.blend')
with bpy.data.libraries.load(str(sourcefile),link=False) as (src,dst):dst.scenes=src.scenes
S=dst.scenes[0];S.name=NAME+' | Final anatomical construction'
PARTS=next(c for c in S.collection.children if 'Separate body' in c.name)
oldbody=next(o for o in PARTS.objects if '.Body' in o.name);head=next(o for o in PARTS.objects if '.Head' in o.name);hair=next(o for o in PARTS.objects if '.Hair' in o.name)
with bpy.data.libraries.load(str(ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Hair/medic-final-for-rigging.blend'),link=False) as (src,dst):dst.objects=['Medic.Body','Medic.Head']
template,templatehead=dst.objects
for node in ast.parse((ROOT/'Tools/Characters/build_medic_fourview.py').read_text(encoding='utf-8')).body:
 if isinstance(node,ast.FunctionDef) and node.name in ('dilate','erode','fill_holes'):exec(compile(ast.Module(body=[node],type_ignores=[]),'masks','exec'))
im=bpy.data.images.load(str(ROOT/'docs/img/새 폴더/04_medic_bald_v2.png'),check_existing=False)
a=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1];g=a[:,:,:3].mean(2)
MV=[('Front',50,505,279),('Left',515,685,600),('Back',740,1210,976),('Right',1220,1390,1305)]
MM={n:fill_holes(erode(dilate(g[:,x0:x1]>.78,3),3)) for n,x0,x1,cx in MV};TM=np.load(BASE/'body-source-masks.npz')
TV=[(n,*d['crop'][::2],d['origin'][0]) for n,d in audit['body_views'].items()]
def groups(m,views,n,y):
 _,x0,x1,cx=next(v for v in views if v[0]==n);xs=np.flatnonzero(m[n][int(np.clip(round(y),0,1023))])+x0-cx
 return [(g[0]/550.,g[-1]/550.) for g in np.split(xs,np.where(np.diff(xs)>3)[0]+1) if len(g)>2]
def span(m,views,n,y):
 gs=groups(m,views,n,y)
 return (gs[0][0],gs[-1][1]) if gs else (-.04,.04)
def smooth(vals,width=17):
 k=np.exp(-np.linspace(-2,2,width)**2);k/=k.sum();return np.convolve(np.pad(vals,width//2,mode='edge'),k,'valid')
def fields(m,views):
 core=[];lc=[];lr=[];front=[];rear=[]
 for py in range(1024):
  gs=groups(m,views,'Front',py);central=[(l,r) for l,r in gs if l<=0<=r]
  if not central:central=sorted(gs,key=lambda p:abs(sum(p)/2))[:2]
  core.append(max([max(abs(l),abs(r)) for l,r in central],default=.04))
  positive=[(max(0,l),r) for l,r in gs if r>0 and (l+r)/2<.25]
  if positive:
   # Combine only the leg nearest the expected limb axis; distal hands stay out.
   l,r=min(positive,key=lambda p:abs(sum(p)/2-.10));lc.append((l+r)/2);lr.append(max(.014,(r-l)/2))
  else:lc.append(.09);lr.append(.025)
  a,b=span(m,views,'Left',py);c,d=span(m,views,'Right',py);front.append((a-d)/2);rear.append((b-c)/2)
 return [smooth(np.array(x,float)) for x in (core,lc,lr,front,rear)]
MF=fields(MM,MV);TF=fields(TM,TV)
SY=np.array([32,159,197,245,351,430,505,680,923,987],float);TY=np.array(C['y'],float)
def val(field,py):return float(np.interp(py,np.arange(1024),field))
def targetpy(py):return float(np.interp(py,SY,TY))
def clamp(v,a,b):return min(b,max(a,v))
def blend(a,b,x):
 t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t)
AS=Vector((.143,.035,1.392));AE=Vector((.224,.026,1.183));AW=Vector((.330,.027,.976))
TS=Vector(C['shoulder']);TE=Vector(C['elbow']);TW=Vector(C['wrist'])
def segment(p,a,b,ta,tb,radius):
 d=b-a;t=(p-a).dot(d)/d.length_squared;hit=a+d*t;q=p-hit
 rot=d.rotation_difference(tb-ta);return ta+(tb-ta)*t+rot@q*radius
def handmap(p):
 u,v,b=C['hand_scale'];q=p-Vector((.333,.026,.973));D=Vector((.40,0,-math.sqrt(.84)));U=Vector((math.sqrt(.84),0,.40))
 return TW+U*(q.x*u)+D*(-q.z*v)+Vector((0,q.y*b,0))
def region(p):
 x=abs(p.x);z=p.z
 if x>.275 and z<1.065:return 'hand'
 if z>1.01 and x>max(.13,.330+(.976-z)*.46-.065):return 'arm'
 return 'leg' if z<.93 else 'core'
def coremap(p):
 py=987-p.z*550;ty=targetpy(py);sc=clamp(val(TF[0],ty)/max(val(MF[0],py),.025),.65,1.65)
 sa,sb=val(MF[3],py),val(MF[4],py);ta,tb=val(TF[3],ty),val(TF[4],ty)
 depthscale=clamp((tb-ta)/max(sb-sa,.04),.65,1.5)
 y=(ta+tb)/2+(p.y-(sa+sb)/2)*depthscale;x=p.x*sc
 if NAME!='Engineer' and 1.19<p.z<1.40 and p.y<0:
  u=clamp(x/max(val(TF[0],ty),.04),-1,1);front=(ta+tb)/2-(tb-ta)/2*math.sqrt(max(0,1-u*u))
  t=blend(1.13,1.21,p.z)*(1-blend(1.38,1.435,p.z));y=y*(1-t)+front*t
 return Vector((x,y,(C['floor']-ty)/550))
def legmap(p):
 py=987-p.z*550;ty=targetpy(py);sl,sr=val(MF[1],py),val(MF[2],py);tl,tr=val(TF[1],ty),val(TF[2],ty)
 x=tl+(abs(p.x)-sl)*clamp(tr/max(sr,.012),.6,1.65);sa,sb=val(MF[3],py),val(MF[4],py);ta,tb=val(TF[3],ty),val(TF[4],ty)
 y=(ta+tb)/2+(p.y-(sa+sb)/2)*clamp((tb-ta)/max(sb-sa,.035),.65,1.5)
 q=Vector((math.copysign(x,p.x),y,(C['floor']-ty)/550));t=blend(.865,.97,p.z)
 q=q.lerp(coremap(p),t)
 if p.z<.18:
  tyfoot=C['floor']-12;sl=val(MF[1],975);sr=val(MF[2],975);tl=val(TF[1],tyfoot);tr=val(TF[2],tyfoot)
  ta,tb=val(TF[3],tyfoot),val(TF[4],tyfoot);sa,sb=val(MF[3],975),val(MF[4],975)
  fx=tl+(abs(p.x)-sl)*clamp(tr/max(sr,.02),.65,1.4)
  fy=(ta+tb)/2+(p.y-(sa+sb)/2)*clamp((tb-ta)/max(sb-sa,.09),.7,1.3)
  foot=Vector((math.copysign(fx,p.x),fy,p.z*((C['floor']-C['y'][-2])/550)/((987-923)/550)))
  q=foot.lerp(q,blend(.12,.18,p.z))
 return q
def warp(p,kind=None):
 p=Vector(p);sign=1 if p.x>=0 else -1;q=Vector((abs(p.x),p.y,p.z));kind=kind or region(p)
 if kind in ('arm','hand'):
  upper=segment(q,AS,AE,TS,TE,C['arm_scale']);lower=segment(q,AE,AW,TE,TW,C['arm_scale']);arm=lower.lerp(upper,blend(1.17,1.24,q.z))
  result=arm.lerp(handmap(q),1-blend(.976,1.065,q.z))
  # Blend the shoulder into the actual chest without a hard region border.
  if q.z>1.32:result=result.lerp(coremap(q),blend(.175,.125,q.x)*blend(1.32,1.43,q.z))
  result.x*=sign;return result
 if kind=='leg':return legmap(p)
 return coremap(p)
coords=[warp(v.co) for v in template.data.vertices];orig=np.array([v.co[:] for v in template.data.vertices]);new=np.array([p[:] for p in coords])
# Fair the displacement in connected transition bands only; fingers and feet
# retain an affine map, so individual digits cannot become interval spikes.
adj=[set() for _ in orig]
for e in template.data.edges:
 a,b=e.vertices;adj[a].add(b);adj[b].add(a)
disp=new-orig
for _ in range(4):
 nxt=disp.copy()
 for i,ns in enumerate(adj):
  x,y,z=orig[i];kind=region(Vector(orig[i]))
  if ns and ((kind=='core' and z<1.43) or .86<z<1.0 and abs(x)<.24 or 1.31<z<1.43):nxt[i]=.78*disp[i]+.22*disp[list(ns)].mean(0)
 disp=nxt
coords=orig+disp
if NAME!='Engineer':
 # The transferred female chest has an inframammary ledge. Rebuild the male
 # pectoral-to-deltoid surface on the existing connectivity: broad thoracic
 # sections, a shallow sternum and one continuous anterior shoulder plane.
 for i,(x,y,z) in enumerate(orig):
  if not 1.12<z<1.44:continue
  kind=region(Vector((x,y,z)));py=987-z*550;ty=targetpy(py)
  ta,tb=val(TF[3],ty),val(TF[4],ty);width=max(val(TF[0],ty),.04)
  xx=coords[i,0];u=clamp(abs(xx)/width,0,1)
  if kind=='core' and y<.025:
   # Broad pectorals merge into the side ribcage; no paired breast pockets.
   surface=(ta+tb)/2-(tb-ta)/2*max(0,1-u*u)**.38
   sternum=.0035*math.exp(-(xx/.025)**2)
   w=blend(1.12,1.20,z)*(1-blend(1.385,1.44,z))
   coords[i,1]=coords[i,1]*(1-w)+(surface+sternum)*w
  if kind=='core' and abs(x)>.075 and 1.15<z<1.335:
   # Keep the latissimus on the side ribcage rather than a wing below the arm.
   w=blend(.075,.125,abs(x))*math.sin(math.pi*clamp((z-1.15)/.185,0,1))
   coords[i,0]*=1-.085*w
   if y>.025:coords[i,1]-=.010*w
  if kind in ('arm','core') and abs(x)>.095 and z>1.29:
   # Shift the anterior deltoid forward into the lateral pectoral insertion.
   lateral=blend(.095,.16,abs(x))*(1-blend(.205,.25,abs(x)))
   vertical=blend(1.29,1.35,z)*(1-blend(1.415,1.445,z))
   front=1-blend(.015,.065,y)
   coords[i,1]-=.025*lateral*vertical*front
  if kind=='arm' and 1.16<z<1.43:
   # Give biceps/triceps an actual round section in depth; a narrow flat
   # upper-arm strip makes the lateral chest read as an oversized lat.
   w=blend(1.16,1.23,z)*(1-blend(1.39,1.435,z))
   center_y=.016;coords[i,1]=center_y+(coords[i,1]-center_y)*(1+.30*w)-.006*w
  if kind=='core' and y>.02 and 1.13<z<1.40:
   w=blend(1.13,1.23,z)*(1-blend(1.35,1.40,z))
   coords[i,1]=.02+(coords[i,1]-.02)*(1-.14*w)
 # Fair actual positions only across the pectoral / deltoid transition, with
 # bounded movement so the source shoulder span and chest depth remain stable.
 for _ in range(6):
  nxt=coords.copy()
  for i,ns in enumerate(adj):
   x,y,z=orig[i]
   if ns and 1.20<z<1.435 and .065<abs(x)<.205:
    delta=coords[list(ns)].mean(0)-coords[i]
    delta[0]=clamp(delta[0],-.003,.003);delta[2]=clamp(delta[2],-.002,.002)
    nxt[i]+=delta*.20
  coords=nxt
 # Calibrate against the actual deformed mesh sections, not the donor image's
 # widths. The accepted female donor has a narrower waist than its drawing;
 # using the drawing as its denominator exaggerates male lats by narrowing the
 # abdomen. Measure the mesh itself before the last reference fit.
 template.data.calc_loop_triangles();tri_indices=np.array([t.vertices[:] for t in template.data.loop_triangles],dtype=int)
 kinds=np.array([region(Vector(p)) for p in orig])
 core_tris=np.array([t for t in tri_indices if sum(kinds[i]=='core' for i in t)>=2]);leg_tris=np.array([t for t in tri_indices if sum(kinds[i]=='leg' for i in t)>=2 and orig[t,0].mean()>.015])
 def measured(indices):
  tr=coords[indices];a=tr;b=np.roll(tr,-1,axis=1);rows=[]
  for z in np.arange(.18,1.46,.012):
   cross=((a[:,:,2]<=z)&(b[:,:,2]>z))|((b[:,:,2]<=z)&(a[:,:,2]>z))
   if not cross.any():continue
   den=b[:,:,2]-a[:,:,2];t=np.divide(z-a[:,:,2],den,out=np.zeros_like(den),where=abs(den)>1e-12)
   q=a+(b-a)*t[:,:,None];points=q[cross]
   rows.append([z,points[:,0].min(),points[:,0].max(),points[:,1].min(),points[:,1].max()])
  return np.array(rows)
 core_sections=measured(core_tris);leg_sections=measured(leg_tris)
 def section(table,z):return [float(np.interp(z,table[:,0],table[:,j])) for j in range(1,5)]
 fitted=coords.copy()
 for i,(x,y,z) in enumerate(orig):
  kind=kinds[i];p=coords[i];py=C['floor']-p[2]*550
  if kind=='core' and z>.94:
   lo,hi,front,rear=section(core_sections,p[2]);rx=max(abs(lo),abs(hi),.02);desired=val(TF[0],py)
   # Above the abdomen, the source row can join chest and arm into one
   # silhouette interval. It must not widen the ribcage to the arm's extent.
   weight=blend(.94,1.01,z)*(1-blend(1.12,1.20,z))
   fitted[i,0]=p[0]*(1+weight*(clamp(desired/rx,.8,1.4)-1))
   ta,tb=val(TF[3],py),val(TF[4],py);actual=(front+rear)/2;target_center=(ta+tb)/2
   new_y=target_center+(p[1]-actual)*clamp((tb-ta)/max(rear-front,.04),.8,1.35)
   fitted[i,1]=p[1]*(1-weight)+new_y*weight
  elif kind=='leg' and .18<p[2]<.94:
   lo,hi,front,rear=section(leg_sections,p[2]);actual_center=(lo+hi)/2;actual_radius=max((hi-lo)/2,.015)
   desired_center=val(TF[1],py);desired_radius=val(TF[2],py);weight=blend(.18,.25,p[2])*(1-blend(.84,.94,p[2]))
   nx=desired_center+(abs(p[0])-actual_center)*clamp(desired_radius/actual_radius,.8,1.45)
   fitted[i,0]=p[0]*(1-weight)+math.copysign(nx,p[0])*weight
 coords=fitted
 for _ in range(4):
  nxt=coords.copy()
  for i,ns in enumerate(adj):
   x,y,z=orig[i]
   if ns and 1.29<z<1.435 and .09<abs(x)<.205:
    delta=coords[list(ns)].mean(0)-coords[i]
    for axis in range(3):delta[axis]=clamp(delta[axis],-.004,.004)
    nxt[i]+=delta*.18
  coords=nxt
if NAME!='Survivor':
 newhead=bpy.data.objects.new(NAME+'.Head.Final',templatehead.data.copy());PARTS.objects.link(newhead);newhead.data.materials.clear();newhead.data.materials.append(head.data.materials[0])
 st=max(v.co.z for v in templatehead.data.vertices);sx,sy,sz=C['head_scale']
 for v in newhead.data.vertices:v.co=(v.co.x*sx,v.co.y*sy,C['headtop']+(v.co.z-st)*sz)
 bpy.data.objects.remove(head,do_unlink=True);head=newhead
neck=min(v.co.z for v in head.data.vertices)
headbase=[v.co for v in head.data.vertices if abs(v.co.z-neck)<.0001]
neckx=max(abs(v.x) for v in headbase);neckcy=(min(v.y for v in headbase)+max(v.y for v in headbase))/2;neckry=(max(v.y for v in headbase)-min(v.y for v in headbase))/2
for i,p in enumerate(orig):
 if p[2]>1.405:
  t=blend(1.405,1.455,p[2]);coords[i,2]=coords[i,2]*(1-t)+(neck-(1.455-p[2]))*t
  if p[2]>1.449:
   coords[i,0]=p[0]*neckx/.045;coords[i,1]=neckcy+p[1]*neckry/.05;coords[i,2]=neck
body=bpy.data.objects.new(NAME+'.Body.Final',template.data.copy());PARTS.objects.link(body);body.data.materials.clear();body.data.materials.append(oldbody.data.materials[0])
for v,p in zip(body.data.vertices,coords):v.co=p
body.data.update();bm=bmesh.new();bm.from_mesh(body.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(body.data);bm.free()
for f in body.data.polygons:f.use_smooth=False
bpy.data.objects.remove(oldbody,do_unlink=True)
# Source topology and parameterization are retained for reproducible skinning.
body['anatomical_template']='Medic.Body accepted connectivity';body['stable_hand_transform']=True
np.savez_compressed(OUT/'anatomical-retarget.npz',source_vertices=orig,target_vertices=coords)
audit['name']=NAME;audit['role']=C['role'];audit['hair_registration']={'uniform_pixels_per_metre':C['hscale'],'anchor_pixel_y':C['anchor'],'views':C['hviews']}
audit['status']='Final construction in progress; render and runtime gates pending.';audit['parts']={}
for ob in (body,head,hair):
 bm=bmesh.new();bm.from_mesh(ob.data);audit['parts'][ob.name]={'vertices':len(bm.verts),'triangles':sum(len(f.verts)-2 for f in bm.faces),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)};bm.free()
audit['total_vertices']=sum(p['vertices'] for p in audit['parts'].values());audit['retarget_config']=C
(OUT/'construction-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
bpy.data.libraries.write(str(OUT/(NAME.lower()+'-fourview-work.blend')),{S},fake_user=True,compress=True)
print('STABLE_BODY_SAVED',NAME,json.dumps(audit['parts']),flush=True)
