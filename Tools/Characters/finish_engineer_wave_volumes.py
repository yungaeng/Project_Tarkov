"""Continuous engineer waves instead of overlapping fragmented projection patches.

Control curves retain the original front-sheet pixel scale. Six-sided closed
sections sweep the long locks through depth; body, head and locked guides stay
unchanged. The actual-head scalp/clearance repair is shared with the survivor.
"""
import bpy,bmesh,numpy as np,json,math,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(r'F:/Git Repository/Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/RemainingCharactersFinal20261211/Engineer'
audit=json.loads((OUT/'construction-audit.json').read_text(encoding='utf-8'))
with bpy.data.libraries.load(str(OUT/'engineer-fourview-work.blend'),link=False) as (src,dst):dst.scenes=src.scenes
S=dst.scenes[0];PARTS=next(c for c in S.collection.children if 'Separate body' in c.name)
body=next(o for o in PARTS.objects if '.Body' in o.name);head=next(o for o in PARTS.objects if '.Head' in o.name);oldhair=next(o for o in PARTS.objects if '.Hair' in o.name)
def digest(o):return hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()).hexdigest()
preserved={o.name:digest(o) for o in S.objects if o.type=='MESH' and o!=oldhair}
SOURCE=ROOT/'docs/img/새 폴더/01_engineer_hair_v2.png';im=bpy.data.images.load(str(SOURCE),check_existing=False);im.pack();im.use_fake_user=True
w,h=im.size;P=np.array(im.pixels[:],dtype=np.float32).reshape(h,w,4)[::-1]
VIEWS=[('Front',0,545,290),('Left',545,1100,805),('Back',1100,1625,1358),('Right',1625,2172,1908)];SCALE=950.;ANCHOR=1705.
hc=np.array([v.co[:] for v in head.data.vertices]);top=hc[:,2].max();cy=(hc[:,1].min()+hc[:,1].max())/2
headtree=BVHTree.FromPolygons([v.co[:] for v in head.data.vertices],[f.vertices[:] for f in head.data.polygons])
vertices=[];faces=[];records=[]
mat=bpy.data.materials.new('Engineer continuous waves clay');mat.use_nodes=True;mat.diffuse_color=(.28,.34,.40,1)
bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Base Color'].default_value=mat.diffuse_color;bs.inputs['Roughness'].default_value=.8
def add(vs,fs):
 n=len(vertices);vertices.extend(tuple(v) for v in vs);faces.extend(tuple(n+i for i in f) for f in fs)
original=(ROOT/'Tools/Characters/rebuild_survivor_hair_clean.py').read_text(encoding='utf-8')
cap=original[original.index('# The inner hair cover'):original.index('for n,x0,x1,cx in VIEWS:')]
cap=cap.replace('top-.235','top-.32').replace("if abs(normal.x)>abs(normal.y):n='Left' if normal.x>0 else 'Right'","if p.y<cy-.012 and normal.y<-.15:n='Front'\n elif abs(normal.x)>abs(normal.y):n='Left' if normal.x>0 else 'Right'")
cap=cap.replace('if p.z>top-.075:return True',"if p.z>top-.075:return True\n if p.z>float(hc[:,2].min())+.025 and p.y>=cy-.035:return True")
exec(compile(cap,'actual_head_scalp','exec'),globals())
def smoothstep(a,b,x):
 t=max(0,min(1,(x-a)/(b-a)));return t*t*(3-2*t)
def sample(points,steps=3):
 p=[Vector(x) for x in points];out=[]
 for i in range(len(p)-1):
  a=p[max(0,i-1)];b=p[i];c=p[i+1];d=p[min(len(p)-1,i+2)]
  for j in range(steps):
   t=j/steps;out.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t))
 out.append(p[-1]);return out
def lock(label,points,width,depth,front=True,depth_axis=(0,1,0)):
 points=sample(points);N=6;vs=[];fs=[]
 if front and label!='SingleCrownCurl':
  for k,p in enumerate(points):
   row=int(np.clip(round(ANCHOR-p.z*SCALE),0,h-1))
   if P[row,290,3]>.5:continue
   t=k/(len(points)-1);r=width*max(.018,(1-smoothstep(.76,1,t))**.65)*(.45+.55*smoothstep(0,.12,t))
   if p.x<0:
    xs=np.flatnonzero(P[row,:290,3]>.5)
    if len(xs):p.x=min(p.x,(xs[-1]-290)/SCALE-r*.9)
   else:
    xs=np.flatnonzero(P[row,291:545,3]>.5)+291
    if len(xs):p.x=max(p.x,(xs[0]-290)/SCALE+r*.9)
 for k,p in enumerate(points):
  t=k/(len(points)-1);tangent=(points[min(k+1,len(points)-1)]-points[max(0,k-1)]).normalized()
  B=Vector(depth_axis);U=B.cross(tangent)
  if U.length<.01:U=Vector((1,0,0))
  U.normalize();B=tangent.cross(U).normalized()
  taper=max(.018,(1-smoothstep(.76,1,t))**.65);root=.45+.55*smoothstep(0,.12,t)
  r=width*taper*root;d=depth*taper*root
  for j in range(N):
   a=math.tau*j/N;vs.append(p+U*(math.cos(a)*r)+B*(math.sin(a)*d))
 for k in range(len(points)-1):
  for j in range(N):fs.append((k*N+j,k*N+(j+1)%N,(k+1)*N+(j+1)%N,(k+1)*N+j))
 fs.extend([tuple(reversed(range(N))),tuple((len(points)-1)*N+j for j in range(N))]);add(vs,fs)
 records.append({'name':label,'control_points_m':[list(p) for p in points],'half_width_m':width,'half_depth_m':depth})
paths=[
 [(200,140),(157,210),(158,278),(173,325),(139,373),(97,413),(124,456),(180,494),(165,538),(112,584),(145,636),(220,685),(225,702)],
 [(260,90),(200,190),(165,270),(193,330),(171,380),(125,440),(153,480),(200,520),(180,570),(146,615),(190,655),(245,690)],
 [(288,90),(245,180),(220,250),(210,310),(218,360),(202,400),(180,440),(190,480),(220,520),(204,570),(185,610),(225,660),(255,677)],
 [(238,110),(185,205),(185,278),(203,330),(177,382),(143,438),(169,488),(217,525),(195,578),(166,620),(208,663),(242,695)],
]
for sign,label in [(-1,'L'),(1,'R')]:
 for j,path in enumerate(paths):
  points=[]
  for k,(px,py) in enumerate(path):
   x=sign*abs((px-290)/SCALE);z=(ANCHOR-py)/SCALE
   if sign>0:x+=.005*math.sin(k*.7+j);z-=j*.003
   t=smoothstep(245,380,py);y=(-.10)*(1-t)+(.065+.015*math.sin(k*.8+j))*t
   if py<290:
    hit=headtree.ray_cast(Vector((x,-2,z)),Vector((0,1,0)),4)[0]
    if hit is not None:y=min(y,hit.y-.009)
   points.append((x,y,z))
  lock('FrontWave.'+label+'.'+str(j+1),points,.026 if j<2 else .022,.012)
# Rear waves form one continuous drape behind the shoulders, with staggered
# tips and a common part; they never project a second fringe across the face.
for j,base_x in enumerate([-.132,-.095,-.058,-.020,.020,.058,.095,.132]):
 points=[];phase=j*.72
 for k in range(11):
  t=k/10;z=top+.006-(.61+.025*math.sin(j))*t
  x=base_x*(.35+.65*smoothstep(0,.3,t))+.031*math.sin(t*math.tau*1.5+phase)*smoothstep(0,.12,t)
  y=cy+.090+.040*smoothstep(0,.20,t)+.052*math.sin(t*math.pi*3.3-.4+j*.10)*smoothstep(0,.20,t)
  if k<3:
   hit=headtree.ray_cast(Vector((x,2,z)),Vector((0,-1,0)),4)[0]
   if hit is not None:y=max(y,hit.y+.008)
  points.append((x,y,z))
 lock('RearWave.'+str(j+1),points,.024,.013,False)
for sign,label in [(-1,'L'),(1,'R')]:
 for j in range(2):
  points=[(sign*.006,-.015,top+.008),(sign*.033,-.078,top-.006),(sign*.070,-.105,top-.042),(sign*(.100+j*.012),-.087,top-.095),(sign*(.122+j*.012),-.045,top-.160)]
  adjusted=[]
  for x,y,z in points:
   hit=headtree.ray_cast(Vector((x,-2,z)),Vector((0,1,0)),4)[0]
   if hit is not None:y=min(y,hit.y-.007)
   adjusted.append((x,y,z))
  lock('PartingSweep.'+label+'.'+str(j+1),adjusted,.021,.009)
 # Broad swept side locks cover the dome with the source's continuous flow.
 for j in range(3):
  points=[(sign*.012,-.020,top+.009-j*.004),(sign*.065,-.052,top-.004-j*.008),(sign*(.112+j*.004),-.018,top-.045-j*.014),(sign*(.126+j*.003),.052,top-.105-j*.017),(sign*.110,.120,top-.160-j*.020),(sign*.085,.153,top-.210-j*.022)]
  adjusted=[]
  for x,y,z in points:
   hit=headtree.ray_cast(Vector((sign*2,y,z)),Vector((-sign,0,0)),4)[0]
   if hit is not None:x=sign*max(abs(x),abs(hit.x)+.009)
   adjusted.append((x,y,z))
  lock('TempleSweep.'+label+'.'+str(j+1),adjusted,.024-j*.0025,.007,False,(sign,0,0))
ahoge=[]
for k,(px,py) in enumerate([(290,100),(280,55),(250,25),(215,22),(180,35),(155,65)]):ahoge.append(((px-290)/SCALE,-.015-.10*k/5,(ANCHOR-py)/SCALE))
lock('SingleCrownCurl',ahoge,.006,.003)
me=bpy.data.meshes.new('Engineer hair | continuous closed waves');me.from_pydata(vertices,[],faces);me.update();me.materials.append(mat)
hair=bpy.data.objects.new('Engineer.Hair.Continuous_Waves',me);PARTS.objects.link(hair)
bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
repair=original[original.index('cover_tree=BVHTree'):original.index('bpy.data.objects.remove(oldhair')]
exec(compile(repair.replace('Survivor','Engineer'),'scalp_clearance_repair','exec'),globals())
bpy.data.objects.remove(oldhair,do_unlink=True)
assert all(digest(bpy.data.objects[n])==h for n,h in preserved.items())
audit['parts']={}
for ob in (body,head,hair):
 bm=bmesh.new();bm.from_mesh(ob.data);audit['parts'][ob.name]={'vertices':len(bm.verts),'faces':len(bm.faces),'triangles':sum(len(f.verts)-2 for f in bm.faces),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)};bm.free()
tree=BVHTree.FromPolygons([v.co[:] for v in me.vertices],[f.vertices[:] for f in me.polygons]);clearance=[]
for f in head.data.polygons:
 if covered(f.center,f.normal):
  outer=headtree.ray_cast(f.center+f.normal*.08,-f.normal,.16)[0]
  if outer is not None and (outer-f.center).length>.003:continue
  hit=tree.ray_cast(f.center+f.normal*.0001,f.normal,.02)[0];clearance.append({'head_face':f.index,'outer_cover_found':hit is not None})
audit['head_surface_clearance_samples']=clearance;audit['head_surface_clearance_failures']=sum(not x['outer_cover_found'] for x in clearance)
audit['total_vertices']=sum(x['vertices'] for x in audit['parts'].values());audit['body_head_and_reference_meshes_unchanged']=True
audit['hair_construction']='Continuous six-sided closed wave volumes from source-pixel front curves, coherent rear drape, paired swept parting, single crown curl, actual-head scalp.'
audit['wave_lock_records']=records
assert audit['total_vertices']<10000 and audit['head_surface_clearance_failures']==0
(OUT/'construction-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
bpy.data.libraries.write(str(OUT/'engineer-fourview-work.blend'),{S},fake_user=True,compress=True)
print('CONTINUOUS_ENGINEER_WAVES_SAVED',audit['total_vertices'],json.dumps(audit['parts']),flush=True)
