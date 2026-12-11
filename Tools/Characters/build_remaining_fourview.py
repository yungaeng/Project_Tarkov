"""Reconstruct remaining character studies from immutable source-pixel graphs.

Run in Blender with CHARACTER = Engineer / Merchant / Survivor. The current
scene and native file are preserved. Writes an isolated scene library, never
the game's runtime assets. Exact lateral grid correspondence is not implied.
"""
import bpy, bmesh, numpy as np, math, ast, json, hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from mathutils.bvhtree import BVHTree

ROOT=Path(r'F:/Git Repository/Project_Tarkov')
CFG={
 'Engineer':dict(body='01_engineer_bald_v2.png',full='01_engineer_v2.png',hair='01_engineer_hair_v2.png',
  views=[('Front',15,455,225),('Left',490,660,596),('Back',730,1175,945),('Right',1260,1445,1330)],
  hairviews=[('Front',0,545,290),('Left',545,1100,805),('Back',1100,1625,1358),('Right',1625,2172,1908)],floor=996,neck=219,
  hscale=950.,anchor=1705.,female=True),
 'Merchant':dict(body='03_merchant_bald_v2.png',full='03_merchant.png',hair='03_merchant_hair_v2.png',
  views=[('Front',8,490,250),('Left',500,685,596),('Back',745,1220,970),('Right',1275,1470,1360)],
  hairviews=[('Front',0,540,286),('Left',540,1090,810),('Back',1090,1620,1358),('Right',1620,2172,1908)],floor=984,neck=220,
  hscale=1700.,anchor=3050.,female=False),
 'Survivor':dict(body='05_survivor.png',full='05_survivor.png',hair='05_survivor_hair_v2.png',
  views=[('Front',15,530,273),('Left',545,725,624),('Back',745,1240,995),('Right',1250,1425,1327)],
  hairviews=[('Front',0,545,280),('Left',545,1100,815),('Back',1100,1620,1360),('Right',1620,2172,1905)],floor=984,neck=171,
  hscale=1850.,anchor=3380.,female=False),
}
C=CFG[CHARACTER];NAME=CHARACTER
OUT=ROOT/'Assets/ArtSource/Characters/RemainingFourView20261211'/NAME
OUT.mkdir(parents=True,exist_ok=True)
S=bpy.data.scenes.new(NAME+' | Original four-view construction')
S.unit_settings.system='METRIC'
def collection(n):
 c=bpy.data.collections.new(NAME+' | '+n);S.collection.children.link(c);return c
REF=collection('01 Original locked planar mesh frames')
PARTS=collection('02 Separate body head hair')
STUDIO=collection('03 Orthographic review')
def mesh(n,vs,fs,col=PARTS,es=()):
 me=bpy.data.meshes.new(n);me.from_pydata(vs,es,fs);me.update();o=bpy.data.objects.new(n,me);col.objects.link(o);return o
def material(n,c):
 m=bpy.data.materials.new(NAME+'.'+n);m.use_nodes=True;m.diffuse_color=(*c,1)
 bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Base Color'].default_value=(*c,1);bs.inputs['Roughness'].default_value=.75;return m
CLAY=material('Body clay',(.57,.61,.65));HAIR=material('Hair clay',(.22,.27,.32))
def load(n):
 p=ROOT/'docs/img/새 폴더'/n;im=bpy.data.images.load(str(p),check_existing=False);im.pack();im.use_fake_user=True
 w,h=im.size;return im,np.array(im.pixels[:],dtype=np.float32).reshape(h,w,4)[::-1],hashlib.sha256(p.read_bytes()).hexdigest()
im,P,sha=load(C['body']);full,F,fullsha=load(C['full']);him,H,hsha=load(C['hair'])
for file,names in [('build_medic_fourview.py',['dilate','erode','fill_holes','skeleton']),('trace_turnaround_cells.py',['hull']),('assemble_traced_five.py',['graph','rdp','complete_graph']),('trace_hair_design_surfaces.py',['boundary_loops'])]:
 for node in ast.parse((ROOT/'Tools/Characters'/file).read_text(encoding='utf-8')).body:
  if isinstance(node,ast.FunctionDef) and node.name in names:exec(compile(ast.Module(body=[node],type_ignores=[]),file,'exec'))
def point(n,x,y,cx,scale=550.,floor=None):
 u=(x-cx)/scale;z=((C['floor'] if floor is None else floor)-y)/scale
 return {'Front':(u,0,z),'Back':(-u,0,z),'Left':(0,u,z),'Right':(0,-u,z)}[n]
LOC={'Front':(0,-.75,0),'Back':(0,.75,0),'Left':(.75,0,0),'Right':(-.75,0,0)}
def lock(o,sourcehash):
 o.hide_render=True;o.hide_select=True;o.lock_location=(True,)*3;o.lock_rotation=(True,)*3;o.lock_scale=(True,)*3;o['source_sha256']=sourcehash;o['immutable_source_pixels']=True
 o.display_type='WIRE'
def source_plane(n,image,x0,x1,cx,scale,floor,sourcehash,height):
 pix=[(x0,height),(x1,height),(x1,0),(x0,0)]
 o=mesh(NAME+'.'+image.name+'.'+n+'.OriginalPNG',[point(n,x,y,cx,scale,floor) for x,y in pix],[(0,1,2,3)],REF);o.location=LOC[n]
 uv=o.data.uv_layers.new(name='Original unwarped pixels')
 for l,(x,y) in zip(o.data.loops,pix):uv.data[l.index].uv=(x/image.size[0],1-y/height)
 m=bpy.data.materials.new(o.name);m.use_nodes=True;nt=m.node_tree;nt.nodes.clear();t=nt.nodes.new('ShaderNodeTexImage');t.image=image;e=nt.nodes.new('ShaderNodeEmission');out=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(t.outputs['Color'],e.inputs[0]);nt.links.new(e.outputs[0],out.inputs[0]);o.data.materials.append(m);lock(o,sourcehash)
MASKS={};GRAPHS={};records={}
gray=P[:,:,:3].mean(2)
for n,x0,x1,cx in C['views']:
 raw=gray[:,x0:x1];mask=fill_holes(erode(dilate(raw>.80,3),3));mask[:45 if NAME=='Merchant' else 20]=False;mask[996:]=False
 if n in ('Front','Back'):
  fine=fill_holes(erode(dilate(raw>.70,1),1));yy,xx=np.indices(mask.shape)
  handzone=(yy>445)&(yy<595)&(abs(xx+x0-cx)>120)
  mask[handzone]=fine[handzone]
 # Survivor's source has no bald panel. Keep its visible face graph, and infer
 # only the covered skull inside its original hair silhouette.
 if NAME=='Survivor':
  yy,xx=np.indices(mask.shape);gx=xx+x0
  if n in ('Front','Back'):
   cap=((gx-cx)/49.)**2+((yy-83)/64.)**2<=1
   mask[:125]=cap[:125]
  else:
   cap=((gx-cx+8)/56.)**2+((yy-80)/65.)**2<=1
   mask[:115]=cap[:115]
 MASKS[n]=mask
 white=(raw>.84)&mask;work=white.copy();cells=[]
 for y,x in zip(*np.where(work)):
  if not work[y,x]:continue
  todo=[(y,x)];work[y,x]=False;edge=[];count=0
  while todo:
   yy,xx=todo.pop();count+=1;bound=False
   for dy,dx in ((0,1),(1,0),(0,-1),(-1,0)):
    ny,nx=yy+dy,xx+dx
    if not(0<=ny<1024 and 0<=nx<x1-x0):bound=True;continue
    if work[ny,nx]:work[ny,nx]=False;todo.append((ny,nx))
    elif not white[ny,nx]:bound=True
   if bound:edge.append((xx+x0,yy))
  if 14<count<12000:
   p=hull(edge)
   if len(p)>2:cells.append({'corners':p})
 pp,ff=graph(cells);whole=np.zeros((1024,1536),dtype=bool);whole[:,x0:x1]=mask
 pp,ff=complete_graph(pp,ff,whole,x0,x1,20)
 safe=dilate(mask,2);valid=[]
 for f in ff:
  good=True
  for a,b in zip(f,f[1:]+f[:1]):
   p=np.array(pp[a]);q=np.array(pp[b]);t=np.linspace(0,1,max(3,int(np.linalg.norm(q-p)/2)))
   xy=np.rint(p[None,:]*(1-t[:,None])+q[None,:]*t[:,None]).astype(int)
   if np.mean(~safe[np.clip(xy[:,1],0,1023),np.clip(xy[:,0]-x0,0,x1-x0-1)])>.09:good=False;break
  if good:valid.append(f)
 ff=valid
 GRAPHS[n]=[pp,ff]
 o=mesh(NAME+'.Body.'+n+'.SourceCells',[point(n,x,y,cx) for x,y in pp],ff,REF);o.location=LOC[n];lock(o,sha)
 o['origin_pixels']=[cx,C['floor']];o['pixels_per_metre']=550.
 source_plane(n,im,x0,x1,cx,550.,C['floor'],sha,1024)
 if C['full']!=C['body']:
  fullcx=993 if NAME=='Merchant' and n=='Back' else cx
  source_plane(n,full,x0,x1,fullcx,550.,C['floor'],fullsha,1024)
 records[n]={'crop':[x0,0,x1,1024],'origin':[cx,C['floor']],'source_cells':len(cells),'vertices':len(pp),'faces':len(ff)}
 print(NAME,'BODY_GRAPH',n,len(pp),len(ff),flush=True)

def span(n,y):
 v=next(v for v in C['views'] if v[0]==n);row=MASKS[n][int(np.clip(round(y),0,1023))];xs=np.flatnonzero(row)+v[1]
 return (xs[0]-v[3],xs[-1]-v[3]) if len(xs) else (-15,15)
def depth(y):
 a,b=span('Left',y);c,d=span('Right',y);return ((a-d)/2,(b-c)/2)
def prepare(n):
 pp,ff=GRAPHS[n];pp=[p[:] for p in pp];ff=[f[:] for f in ff]
 # Split disjoint surface fans before closing their boundary.
 inc={i:[] for i in range(len(pp))}
 for fi,f in enumerate(ff):
  for i in f:inc[i].append(fi)
 for i,fids in inc.items():
  pending=set(fids);fans=[]
  while pending:
   todo=[pending.pop()];fan=[]
   while todo:
    fi=todo.pop();fan.append(fi);a=set(ff[fi])-{i}
    for fj in list(pending):
     if a&(set(ff[fj])-{i}):pending.remove(fj);todo.append(fj)
   fans.append(fan)
  for fan in fans[1:]:
   j=len(pp);pp.append(pp[i][:])
   for fi in fan:ff[fi]=[j if v==i else v for v in ff[fi]]
 used=sorted({i for f in ff for i in f});mp={v:i for i,v in enumerate(used)};pp=[pp[i] for i in used];ff=[[mp[i] for i in f] for f in ff]
 edges={}
 for f in ff:
  for a,b in zip(f,f[1:]+f[:1]):edges[tuple(sorted((a,b)))]=edges.get(tuple(sorted((a,b))),0)+1
 ee={e for e,c in edges.items() if c==1};adj={}
 for a,b in ee:adj.setdefault(a,[]).append(b);adj.setdefault(b,[]).append(a)
 loops=[]
 while ee:
  a,b=next(iter(ee));loop=[a];ee.remove(tuple(sorted((a,b))));cur=b
  while cur!=a:
   loop.append(cur);nexts=[j for j in adj[cur] if tuple(sorted((cur,j))) in ee]
   if not nexts:break
   nxt=nexts[0];ee.remove(tuple(sorted((cur,nxt))));cur=nxt
  if cur==a:loops.append(loop)
 vs=[];v=next(v for v in C['views'] if v[0]==n);cx=v[3];x0=v[1]
 for px,py in pp:
  xs=np.flatnonzero(MASKS[n][int(np.clip(round(py),0,1023))])+x0
  groups=[g for g in np.split(xs,np.where(np.diff(xs)>3)[0]+1) if len(g)]
  g=min(groups,key=lambda g:max(g[0]-px,px-g[-1],0)) if groups else [px-2,px+2]
  mid=(g[0]+g[-1])/2;rx=max(2,(g[-1]-g[0])/2);a,b=depth(py);cy=(a+b)/2;ry=(b-a)/2
  if 225<py<585 and abs(mid-cx)>85:cy=9;ry=min(ry,rx*.95)
  u=float(np.clip((px-mid)/rx,-1,1));dy=max(.4,ry*math.sqrt(max(0,1-u*u)));y=cy+(-dy if n=='Front' else dy)
  if C['female'] and n=='Front' and 240<py<330 and abs(mid-cx)<45:
   y+=(1-math.exp(-((abs(px-cx)-30)/23)**2))*13*math.sin(math.pi*(py-240)/90)**1.3*(1-u*u)**1.5
  vs.append(((px-cx)/550*(1 if n=='Front' else -1),y/550,(C['floor']-py)/550))
 return vs,ff,loops
fv,ff,fl=prepare('Front');rv,rf,rl=prepare('Back');offset=len(fv)
# Reconcile only the narrow silhouette seam between independently drawn views.
# Source plane vertices remain untouched. Interior cell coordinates are retained.
from mathutils import kdtree
fa=sorted({i for l in fl for i in l});ra=sorted({i for l in rl for i in l})
if fa and ra:
 ft=kdtree.KDTree(len(fa));rt=kdtree.KDTree(len(ra))
 for i,j in enumerate(fa):ft.insert((fv[j][0],0,fv[j][2]),j)
 for i,j in enumerate(ra):rt.insert((rv[j][0],0,rv[j][2]),j)
 ft.balance();rt.balance();of=np.array(fv);orr=np.array(rv)
 for ids,coords,tree,other in [(fa,fv,rt,orr),(ra,rv,ft,of)]:
  for i in ids:
   v=np.array(coords[i]);hit,j,d=tree.find((v[0],0,v[2]))
   if d<.045:
    v[[0,2]]=.5*v[[0,2]]+.5*other[j,[0,2]];coords[i]=tuple(v)
vertices=fv+rv;faces=ff+[[v+offset for v in reversed(f)] for f in rf]
rl=[[i+offset for i in l] for l in rl];fl.sort(key=len,reverse=True);rl.sort(key=len,reverse=True)
def area(loop):return sum(vertices[a][0]*vertices[b][2]-vertices[b][0]*vertices[a][2] for a,b in zip(loop,loop[1:]+loop[:1]))
used=set()
for li,left in enumerate(fl):
 center=np.mean([vertices[i] for i in left],0);choices=[j for j in range(len(rl)) if j not in used]
 if not choices:faces.append(left);continue
 j=min(choices,key=lambda j:np.linalg.norm(center-np.mean([vertices[i] for i in rl[j]],0)));other=np.mean([vertices[i] for i in rl[j]],0)
 if li>0 and np.linalg.norm((center-other)[[0,2]])>.04:faces.append(left);continue
 right=rl[j][:];used.add(j)
 if area(left)*area(right)<0:right.reverse()
 k=max(range(len(left)),key=lambda k:vertices[left[k]][2]);left=left[k:]+left[:k]
 k=min(range(len(right)),key=lambda k:np.linalg.norm(np.array(vertices[left[0]])[[0,2]]-np.array(vertices[right[k]])[[0,2]]));right=right[k:]+right[:k]
 m,n=len(left),len(right);a=np.array([vertices[i] for i in left+[left[0]]])[:,[0,2]];b=np.array([vertices[i] for i in right+[right[0]]])[:,[0,2]]
 cost=np.full((m+1,n+1),np.inf);prev=np.zeros((m+1,n+1),np.int8);cost[0,0]=0
 for ii in range(m+1):
  for jj in range(n+1):
   if ii==jj==0:continue
   opts=[cost[ii-1,jj-1] if ii and jj else np.inf,cost[ii-1,jj]+1e-6 if ii else np.inf,cost[ii,jj-1]+1e-6 if jj else np.inf]
   k=int(np.argmin(opts));cost[ii,jj]=opts[k]+float(np.sum((a[ii]-b[jj])**2));prev[ii,jj]=k
 ii,jj=m,n
 while ii or jj:
  k=prev[ii,jj];pi=ii-int(k in (0,1));pj=jj-int(k in (0,2));va,vb=left[pi%m],right[pj%n]
  faces.append([va,vb,right[jj%n],left[ii%m]] if k==0 else [va,vb,left[ii%m]] if k==1 else [va,vb,right[jj%n]])
  ii,jj=pi,pj
for j,l in enumerate(rl):
 if j not in used:faces.append(list(reversed(l)))
whole=mesh(NAME+'.Construction.SourceCellShell',vertices,faces);whole.data.materials.append(CLAY)
neck=(C['floor']-C['neck'])/550
made_parts={}
for label,upper in [('Head',True),('Body',False)]:
 ob=bpy.data.objects.new(NAME+'.'+label,whole.data.copy());PARTS.objects.link(ob);bm=bmesh.new();bm.from_mesh(ob.data)
 bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1e-6,plane_co=(0,0,neck),plane_no=(0,0,1),clear_inner=upper,clear_outer=not upper)
 ee=[e for e in bm.edges if e.is_boundary and all(abs(v.co.z-neck)<1e-5 for v in e.verts)]
 if ee:bmesh.ops.holes_fill(bm,edges=ee,sides=0)
 bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(ob.data);bm.free()
 for p in ob.data.polygons:p.use_smooth=False
 ob['source']=C['body'];ob['construction']='Independent front/back source cell graphs, side-profile depth, monotone boundary seam';ob['neck_joint_m']=neck
 made_parts[label]=ob
bpy.data.objects.remove(whole,do_unlink=True)
REF.hide_render=True;REF.hide_viewport=True
np.savez_compressed(OUT/'body-source-masks.npz',**MASKS)
(OUT/'body-source-cells.json').write_text(json.dumps({'source':C['body'],'sha256':sha,'views':{n:{'points':p,'faces':f} for n,(p,f) in GRAPHS.items()}},ensure_ascii=False),encoding='utf-8')

# Reuse the source-lock extraction, parameterized for each original sheet.
# The extraction preserves original contours; only their unobserved depth is
# lifted onto the actual skull / the back of long hair.
head=made_parts['Head'];body=made_parts['Body']
headtree=BVHTree.FromPolygons([v.co[:] for v in head.data.vertices],[p.vertices[:] for p in head.data.polygons])
bodytree=BVHTree.FromPolygons([v.co[:] for v in body.data.vertices],[p.vertices[:] for p in body.data.polygons])
co=np.array([v.co[:] for v in head.data.vertices]);headtop=co[:,2].max();headbottom=co[:,2].min();hc=co.mean(0);hx=(co[:,0].max()-co[:,0].min())/2;hy=(co[:,1].max()-co[:,1].min())/2
parts=[];hairrecords={}
def make(n,vs,fs):
 ob=mesh(n,vs,fs);ob.data.materials.append(HAIR);parts.append(ob);return ob
def depth_point(n,px,py,cx):
 u=(px-cx)/C['hscale'];z=(C['anchor']-py)/C['hscale'];s=-1 if n=='Front' else 1
 zc=headtop-.12;dz=(z-zc)/.16
 if n in ('Front','Back'):
  x=u if n=='Front' else -u;y=hc[1]+s*(hy+.012)*math.sqrt(max(.05,1-(x/(hx+.02))**2-dz**2))
  if z<headbottom:y=hc[1]+s*(hy+.012)
  hit=headtree.ray_cast(Vector((x,s*2,z)),Vector((0,-s,0)),4)[0]
  if hit is not None:y=min(y,hit.y-.004) if s<0 else max(y,hit.y+.004)
  if z<headbottom and n=='Back':
   hit=bodytree.ray_cast(Vector((x,2,z)),Vector((0,-1,0)),4)[0]
   if hit is not None:y=max(y,hit.y+.008)
 else:
  y=u if n=='Left' else -u;s=1 if n=='Left' else -1
  x=s*(hx+.012)*math.sqrt(max(.05,1-((y-hc[1])/(hy+.02))**2-dz**2))
  if z<headbottom:x=s*(hx+.018)
  hit=headtree.ray_cast(Vector((s*2,y,z)),Vector((-s,0,0)),4)[0]
  if hit is not None:x=min(x,hit.x-.004) if s<0 else max(x,hit.x+.004)
  # A side drawing's unobserved sheet must wrap around the cheek rather than
  # collapsing onto the face centre at the edge of the inferred ellipsoid.
  if y<hc[1]-.025 and z<headtop-.065:x=s*max(abs(x),hx*.94)
 return Vector((x,y,z))

# Parameterize the tested closed-lock extractor without executing its scene
# clearing, saving, or scalp-generation blocks.
text=(ROOT/'Tools/Characters/build_survivor_source_locks.py').read_text(encoding='utf-8')
text=text[text.index("for name,x0,x1,cx in [('Front'"):text.index('# One hair object, separate')]
text=text.replace("for name,x0,x1,cx in [('Front',0,545,280),('Left',545,1100,815),('Back',1100,1620,1360),('Right',1620,2172,1905)]:","for name,x0,x1,cx in C['hairviews']:")
text=text.replace("'Survivor.Hair.'","NAME+'.Hair.'").replace("records[name]","hairrecords[name]")
text=text.replace('for poly in cells[ri]:','for poly in cells[ri][::5]:')
text=text.replace('rdp(boundary[:mid+1],1.8)','rdp(boundary[:mid+1],2.5)').replace('rdp(boundary[mid:]+[boundary[0]],1.8)','rdp(boundary[mid:]+[boundary[0]],2.5)')
text=text.replace("if name in ['Front','Back'] and ny<nx*.58:continue","if name in ['Front','Back'] and ny<nx*.4:continue")
text=text.replace("if name in ['Left','Right'] and nx<ny*.58:continue","if name in ['Left','Right'] and nx<ny*.4:continue")
text=text.replace("center=np.mean(pv,0);nx=", "center=np.mean(pv,0)\n  if center[2]>headtop+.018 and name!='Front':continue\n  nx=")
# Hair outlines are actual planar edge meshes, including every original stroke.
for n,x0,x1,cx in C['hairviews']:
 raw=H[:,x0:x1];ink=skeleton((raw[:,:,:3].mean(2)<.94)&(raw[:,:,3]>.5));pts=np.argwhere(ink);ids={tuple(p):i for i,p in enumerate(pts)};edges=[]
 for i,(y,x) in enumerate(pts):
  for dy,dx in [(0,1),(1,0),(1,1),(1,-1)]:
   j=ids.get((y+dy,x+dx))
   if j is not None and not(dy and dx and ((y,x+dx) in ids or (y+dy,x) in ids)):edges.append((i,j))
 ob=mesh(NAME+'.Hair.'+n+'.OriginalStrokes',[point(n,x+x0,y,cx,C['hscale'],C['anchor']) for y,x in pts],[],REF,edges);ob.location=LOC[n];lock(ob,hsha)
 source_plane(n,him,x0,x1,cx,C['hscale'],C['anchor'],hsha,H.shape[0])
Pbody=P;P=H
exec(compile(text,'source_lock_extraction','exec'))
P=Pbody
# Close the covered crown with the existing skull's own topology; preserve the
# face opening. It sits beneath the independently traced locks.
capfaces=[]
for f in head.data.polygons:
 c=f.center
 if c.z>headtop-.075 or (c.y>hc[1]+.005 and c.z>headtop-.205) or (abs(c.x)>hx*.83 and c.z>headtop-.14):capfaces.append(tuple(f.vertices))
used=sorted({i for f in capfaces for i in f});mp={i:j for j,i in enumerate(used)}
cv=[]
for i in used:
 p=head.data.vertices[i].co.copy();p.x*=1.035;p.y=hc[1]+(p.y-hc[1])*1.035;p.z+=.004;cv.append(tuple(p))
cf=[tuple(mp[i] for i in f) for f in capfaces];ec={}
for f in cf:
 for a,b in zip(f,f[1:]+f[:1]):ec[tuple(sorted((a,b)))]=ec.get(tuple(sorted((a,b))),0)+1
nv=len(cv);cv+=[(x*.985,hc[1]+(y-hc[1])*.985,z-.002) for x,y,z in cv[:]];cf+= [tuple(i+nv for i in reversed(f)) for f in cf[:]]
for (a,b),count in ec.items():
 if count==1:cf.append((a,b,b+nv,a+nv))
if cf:make(NAME+'.Hair.CoveredScalp',cv,cf)
vs=[];fs=[]
for ob in parts:
 off=len(vs);vs.extend(tuple(v.co) for v in ob.data.vertices);fs.extend(tuple(off+i for i in f.vertices) for f in ob.data.polygons)
hair=mesh(NAME+'.Hair',vs,fs);hair.data.materials.append(HAIR)
for ob in parts:bpy.data.objects.remove(ob,do_unlink=True)
bm=bmesh.new();bm.from_mesh(hair.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(hair.data);bm.free()
for p in hair.data.polygons:p.use_smooth=False

S.render.engine='BLENDER_WORKBENCH';S.render.image_settings.file_format='PNG';S.render.film_transparent=True
S.display.shading.light='STUDIO';S.display.shading.color_type='MATERIAL';S.display.shading.show_cavity=True;S.display.shading.show_shadows=True;S.view_settings.view_transform='Standard'
S.render.resolution_x=540;S.render.resolution_y=1000;S.render.resolution_percentage=100
review_cameras={}
for n,loc in [('Front',(0,-5,.9)),('Left',(5,0,.9)),('Back',(0,5,.9)),('Right',(-5,0,.9)),('Oblique',(3,-5,2.5))]:
 cd=bpy.data.cameras.new(NAME+'.Review.'+n);cd.type='ORTHO';cd.ortho_scale=1.95;cam=bpy.data.objects.new(cd.name,cd);STUDIO.objects.link(cam);cam.location=loc;cam.rotation_euler=(Vector((0,0,.9))-cam.location).to_track_quat('-Z','Y').to_euler()
 review_cameras[n]=cam
S.camera=review_cameras['Oblique']
audit={'name':NAME,'sources':{C['body']:sha,C['hair']:hsha,C['full']:fullsha},'body_views':records,'hair_source_locks':hairrecords,'hair_registration':{'uniform_pixels_per_metre':C['hscale'],'anchor_pixel_y':C['anchor'],'views':C['hairviews']},'parts':{},'exact_four_view_polygon_match':False,'runtime_installed':False,'status':'Construction pass; inspect saved meshes against all source views before acceptance.','source_conflicts':['Front and back widths and grid placements differ. Side arms are down while front and back arms use A pose.']}
if NAME=='Survivor':audit['source_conflicts'].append('No bald source supplied; covered skull inferred inside original hair silhouette.')
for ob in [body,head,hair]:
 bm=bmesh.new();bm.from_mesh(ob.data);audit['parts'][ob.name]={'vertices':len(bm.verts),'faces':len(bm.faces),'triangles':sum(len(f.verts)-2 for f in bm.faces),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)};bm.free()
audit['total_vertices']=sum(v['vertices'] for v in audit['parts'].values())
(OUT/'construction-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
S['status']=audit['status'];S['source_frames_immutable']=True
bpy.data.libraries.write(str(OUT/(NAME.lower()+'-fourview-work.blend')),{S},fake_user=True,compress=True)
print('SAVED_CHARACTER',json.dumps(audit,ensure_ascii=False),flush=True)
