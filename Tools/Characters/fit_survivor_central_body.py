"""Edit only the central body against all four immutable full-body frames."""
import bpy,bmesh,numpy as np,hashlib,json,math
from pathlib import Path
from mathutils import Vector,kdtree
ROOT=Path(r'F:/Git Repository/Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/SurvivorHair20261211'
S=bpy.context.scene
assert S.name=='SURVIVOR | Full-body original four-view check'
frames=[o for o in S.objects if o.name.startswith('Survivor.FullBody.') and ('OriginalPixelStrokes' in o.name or 'OriginalPNG' in o.name)]
def digest(o):
 return hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()+np.array(o.matrix_world,dtype=np.float64).tobytes()).hexdigest()
hashes={o.name:digest(o) for o in frames}
body=bpy.data.objects['Survivor.FullBody.Study_NOT_MATCHED'];body.data=body.data.copy();body.name='Survivor.Body.Central_FourView_Fit'
old=np.array([v.co[:] for v in body.data.vertices],dtype=float)
m=np.load(OUT/'fullbody-source-masks.npz')
VIEWS=[('Front',0,535,273,0,1),('Back',740,1245,995,0,-1),('Left',540,730,624,1,1),('Right',1248,1430,1327,1,-1)]
body.data.calc_loop_triangles();indices=np.array([p.vertices[:] for p in body.data.loop_triangles]);tris=old[indices]
def sections(tr,z,axis,gap=.0015):
 aa=tr;bb=np.roll(tr,-1,axis=1);cross=((aa[:,:,2]<=z)&(bb[:,:,2]>z))|((bb[:,:,2]<=z)&(aa[:,:,2]>z))
 valid=cross.sum(1)>=2
 if not valid.any():return []
 a=aa[valid];b=bb[valid];c=cross[valid];den=b[:,:,2]-a[:,:,2]
 t=np.divide(z-a[:,:,2],den,out=np.zeros_like(den),where=abs(den)>1e-12)
 x=a[:,:,axis]+t*(b[:,:,axis]-a[:,:,axis]);lo=np.min(np.where(c,x,np.inf),1);hi=np.max(np.where(c,x,-np.inf),1)
 out=[]
 for l,h in sorted(zip(lo,hi)):
  if out and l<=out[-1][1]+gap:out[-1][1]=max(out[-1][1],float(h))
  else:out.append([float(l),float(h)])
 return [r for r in out if r[1]-r[0]>.0005]
def source_groups(name,py):
 n,x0,x1,cx,ax,sign=next(v for v in VIEWS if v[0]==name)
 xs=np.flatnonzero(m[name][int(np.clip(round(py),0,1023))])+x0
 out=[sorted([sign*(g[0]-cx)/550,sign*(g[-1]-cx)/550]) for g in np.split(xs,np.where(np.diff(xs)>3)[0]+1) if len(g)>2]
 return sorted(out)
def blended(a,b):
 if not a:return b
 if not b:return a
 if len(a)==len(b):return [[(p+r)/2,(q+s)/2] for (p,q),(r,s) in zip(a,b)]
 return [[(a[0][0]+b[0][0])/2,(a[-1][1]+b[-1][1])/2]]
rows=np.arange(.005,1.548,.004)
sx=[sections(tris,z,0) for z in rows];sy=[sections(tris,z,1) for z in rows]
tx=[blended(source_groups('Front',987-z*550),source_groups('Back',987-z*550)) for z in rows]
ty=[blended(source_groups('Left',987-z*550),source_groups('Right',987-z*550)) for z in rows]
def transfer(x,a,b):
 if not a or not b:return x
 aa=min(a,key=lambda r:max(r[0]-x,x-r[1],0));bb=min(b,key=lambda r:max(r[0]-x,x-r[1],0))
 if len(a)==len(b):bb=b[a.index(aa)]
 if max(bb[0]-x,x-bb[1],0)>.025:return x
 scale=np.clip((bb[1]-bb[0])/max(aa[1]-aa[0],.002),.78,1.25)
 return sum(bb)/2+(x-sum(aa)/2)*scale
new=old.copy()
for i,(x,y,z) in enumerate(old):
 py=987-z*550
 if py<145:continue # separate hair reference must not inflate the skull
 js=np.flatnonzero(abs(rows-z)<.007)
 if not len(js):js=[int(np.argmin(abs(rows-z)))]
 dx=[];dy=[]
 for j in js:
  dx.append(transfer(x,sx[j],tx[j])-x)
  if sy[j] and ty[j]:
   a,b=sy[j][0][0],sy[j][-1][1];c,d=ty[j][0][0],ty[j][-1][1]
   scale=np.clip((d-c)/max(b-a,.015),.86,1.17)
   dy.append((c+d)/2+(y-(a+b)/2)*scale-y)
 new[i,0]+=np.clip(np.mean(dx),-.018,.018)
 if dy:new[i,1]+=np.clip(np.mean(dy),-.025,.025)
 if py>955:new[i,2]-=.0025*np.clip((py-955)/29,0,1)
adj=[set() for _ in old]
for e in body.data.edges:
 a,b=e.vertices;adj[a].add(b);adj[b].add(a)
disp=new-old
for _ in range(3):
 nxt=disp.copy()
 for i,ns in enumerate(adj):
  if ns:nxt[i]=.8*disp[i]+.2*disp[list(ns)].mean(0)
 disp=nxt
new=old+disp
for v,p in zip(body.data.vertices,new):v.co=p
body.data.update()
# Fit interior mesh junctions toward original drawn grid intersections. A small,
# bounded displacement preserves volume and avoids snapping hands to torso cells.
trees={};nodecounts={}
for name,x0,x1,cx,ax,sign in VIEWS:
 ref=bpy.data.objects['Survivor.FullBody.'+name+'.OriginalPixelStrokes'];degree=np.zeros(len(ref.data.vertices),dtype=int)
 for e in ref.data.edges:
  degree[e.vertices[0]]+=1;degree[e.vertices[1]]+=1
 pts=[v.co.copy() for v in ref.data.vertices if degree[v.index]>=3]
 kd=kdtree.KDTree(len(pts))
 for k,p in enumerate(pts):kd.insert(p,k)
 kd.balance();trees[name]=kd;nodecounts[name]=len(pts)
for iteration in range(4):
 body.data.update();normals=np.array([v.normal[:] for v in body.data.vertices]);cur=np.array([v.co[:] for v in body.data.vertices]);delta=np.zeros_like(cur)
 for i,(x,y,z) in enumerate(cur):
  py=987-z*550
  if not 180<py<930 or (abs(x)>.29 and py>440):continue
  nx,ny,nz=normals[i];w=0
  for name,ax,sgn,visible in [('Front',0,1,-ny),('Back',0,-1,ny),('Left',1,1,nx),('Right',1,-1,-nx)]:
   if visible<.58:continue
   p=Vector((x,0,z)) if ax==0 else Vector((0,y,z))
   hit,k,d=trees[name].find(p)
   if d>.021:continue
   q=np.array(hit);dd=q-np.array(p)
   # Primary screen coordinates only; never drag the hidden depth coordinate.
   if ax==0:dd[1]=0
   else:dd[0]=0
   dd=np.clip(dd,-.0018,.0018)
   delta[i]+=dd*visible;w+=visible
  if w:delta[i]/=w
 for i,ns in enumerate(adj):
  if ns:delta[i]=.85*delta[i]+.15*delta[list(ns)].mean(0)
 cur+=delta*.55
 for v,p in zip(body.data.vertices,cur):v.co=p
bm=bmesh.new();bm.from_mesh(body.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(body.data);bm.free()
body.data.update()
after=np.array([v.co[:] for v in body.data.vertices]);at=after[indices]
res={}
for name,x0,x1,cx,ax,sign in VIEWS:
 before=[];post=[]
 for z in rows:
  gg=source_groups(name,987-z*550)
  if not gg:continue
  targets=(gg[0][0],gg[-1][1]);aa=sections(at,z,ax);oo=sections(tris,z,ax)
  if aa and oo:
   before.extend([abs(oo[0][0]-targets[0]),abs(oo[-1][1]-targets[1])]);post.extend([abs(aa[0][0]-targets[0]),abs(aa[-1][1]-targets[1])])
 res[name]={'mean_outer_error_px_before':float(np.mean(before)*550),'mean_outer_error_px_after':float(np.mean(post)*550),'p95_outer_error_px_after':float(np.percentile(post,95)*550)}
bm=bmesh.new();bm.from_mesh(body.data)
audit={'original_frame_hashes':hashes,'frames_unchanged':all(digest(o)==hashes[o.name] for o in frames),
 'central_body_vertices_modified':int(np.count_nonzero(np.linalg.norm(after-old,axis=1)>1e-8)),
 'max_vertex_displacement_mm':float(np.linalg.norm(after-old,axis=1).max()*1000),'triangles':sum(len(f.verts)-2 for f in bm.faces),
 'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges),
 'projection_errors':res,'source_grid_nodes':nodecounts,'exact_four_view_polygon_match':False}
bm.free();assert audit['frames_unchanged'] and audit['nonmanifold_edges']==0 and audit['boundary_edges']==0
body['exact_four_view_polygon_match']=False;body['method']='Only central body vertices changed. Four immutable source contours and drawn grid nodes drive a bounded fit.'
body.show_wire=True;body.show_all_edges=True
for o in S.objects:o.select_set(False)
body.select_set(True);bpy.context.view_layer.objects.active=body
(OUT/'central-body-fit-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
S.name='SURVIVOR | Central body fitted - original frames fixed'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'survivor-central-body-hair-work.blend'))
print('CENTRAL_BODY_EDITED',json.dumps(audit),flush=True)
