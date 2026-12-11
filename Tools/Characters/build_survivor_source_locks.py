"""Separate closed hair locks traced from original polygons, on curved head depth.

Only unobserved depth is inferred. Source image/planar meshes remain immutable.
This is not a certificate of simultaneous four-view grid correspondence.
"""
import bpy,bmesh,numpy as np,math,ast,json,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
ROOT=Path(r'F:/Git Repository/Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/SurvivorHair20261211'
S=bpy.context.scene;body=bpy.data.objects['Survivor.Body.Central_FourView_Fit']
# Rebuild only this tool's generated hair; keep every original frame intact.
for c in list(bpy.data.collections):
 if c.name.startswith('05 | HAIR separate closed source locks') or c.name.startswith('06 | HAIR source locks before assembly'):
  for ob in list(c.objects):bpy.data.objects.remove(ob,do_unlink=True)
  bpy.data.collections.remove(c)
def fingerprint(o):return hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()+np.array(o.matrix_world,dtype=np.float64).tobytes()).hexdigest()
refs=[o for o in bpy.data.objects if o.type=='MESH' and ('OriginalPixelStrokes' in o.name or 'OriginalPNG' in o.name or o.name.startswith('Survivor.Hair.Frame.'))]
hashes={o.name:fingerprint(o) for o in refs};bodyhash=fingerprint(body)
for filename,names in [('trace_hair_design_surfaces.py',['rdp','boundary_loops']),('trace_turnaround_cells.py',['hull']),('build_medic_fourview.py',['dilate'])]:
 tree=ast.parse((ROOT/'Tools/Characters'/filename).read_text(encoding='utf-8'))
 for node in tree.body:
  if isinstance(node,ast.FunctionDef) and node.name in names:exec(compile(ast.Module(body=[node],type_ignores=[]),'source_trace_helpers','exec'))
im=bpy.data.images.get('05_survivor_hair_v2.png');P=np.array(im.pixels[:],dtype=np.float32).reshape(724,2172,4)[::-1]
sourcehash=hashlib.sha256(bytes(im.packed_file.data)).hexdigest()
col=bpy.data.collections.new('05 | HAIR separate closed source locks');S.collection.children.link(col)
construction=bpy.data.collections.new('06 | HAIR source locks before assembly - hidden');S.collection.children.link(construction)
mat=bpy.data.materials.new('Survivor source hair - neutral clay');mat.use_nodes=True;mat.diffuse_color=(.25,.29,.34,1)
bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Base Color'].default_value=(.25,.29,.34,1);bs.inputs['Roughness'].default_value=.72
bvh=BVHTree.FromPolygons([v.co[:] for v in body.data.vertices],[p.vertices[:] for p in body.data.polygons],all_triangles=False)
parts=[];records={};SCALE=1750.;ANCHOR=3270.
def make(name,vs,fs):
 me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update();ob=bpy.data.objects.new(name,me);construction.objects.link(ob);me.materials.append(mat)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free();parts.append(ob);return ob
def depth_point(name,px,py,cx):
 u=(px-cx)/SCALE;z=(ANCHOR-py)/SCALE;dz=(z-1.645)/.16
 if name in ['Front','Back']:
  x=u;s=-1 if name=='Front' else 1
  y=.008+s*.132*math.sqrt(max(.025,1-(x/.142)**2-dz**2))
  h=bvh.ray_cast(Vector((x,s*2,z)),Vector((0,-s,0)),4)[0]
  if h is not None:y=min(y,h.y-.003) if s<0 else max(y,h.y+.003)
 else:
  y=u if name=='Left' else -u;s=1 if name=='Left' else -1
  x=s*.132*math.sqrt(max(.025,1-((y-.008)/.155)**2-dz**2))
  h=bvh.ray_cast(Vector((s*2,y,z)),Vector((-s,0,0)),4)[0]
  if h is not None:x=max(x,h.x+.003) if s>0 else min(x,h.x-.003)
 return Vector((x,y,z))

# Thin closed scalp under the locks. Face and ear openings remain anatomical;
# this geometry is part of hair, never joined into the body mesh.
N=32;R=10;vs=[(0,.008,1.782)];fs=[]
for k in range(1,R+1):
 t=k/R;f=math.sin(t*math.pi/2)
 for j in range(N):
  theta=2*math.pi*j/N;front=max(math.cos(theta),0)
  rim=1.585+.110*front**2
  vs.append((.117*math.sin(theta)*f,.008-.128*math.cos(theta)*f,1.782-(1.782-rim)*(1-math.cos(t*math.pi/2))))
for j in range(N):fs.append((0,1+j,1+(j+1)%N))
for k in range(R-1):
 for j in range(N):
  a=1+k*N+j;b=1+k*N+(j+1)%N;fs.append((a,b,b+N,a+N))
n=len(vs);vs.extend([(x*.975,.008+(y-.008)*.975,z-.0025) for x,y,z in vs[:n]])
fs+= [tuple(v+n for v in reversed(f)) for f in fs[:]]
for j in range(N):
 a=1+(R-1)*N+j;b=1+(R-1)*N+(j+1)%N;fs.append((a,b,b+n,a+n))
make('Survivor.Hair.UnderScalp',vs,fs)

for name,x0,x1,cx in [('Front',0,545,280),('Left',545,1100,815),('Back',1100,1620,1360),('Right',1620,2172,1905)]:
 raw=P[:,x0:x1];gray=raw[:,:,:3].mean(2);white=(raw[:,:,3]>.5)&(gray>.12);work=white.copy();hh,ww=white.shape
 labels=np.zeros_like(work,dtype=np.int32);regions=[]
 for y,x in zip(*np.where(work)):
  if not work[y,x]:continue
  todo=[(y,x)];work[y,x]=False;pix=[]
  while todo:
   yy,xx=todo.pop();pix.append((yy,xx))
   for dy,dx in [(0,1),(0,-1),(1,0),(-1,0)]:
    ny,nx=yy+dy,xx+dx
    if 0<=ny<hh and 0<=nx<ww and work[ny,nx]:work[ny,nx]=False;todo.append((ny,nx))
  if 100<len(pix)<25000:
   idx=len(regions)+1;yy,xx=zip(*pix);labels[yy,xx]=idx;regions.append(pix)
 # Fine white-cell polygons capture the actual light triangular source grid.
 fine=(raw[:,:,3]>.5)&(gray>.92);work=fine.copy();cells={k:[] for k in range(1,len(regions)+1)}
 for y,x in zip(*np.where(work)):
  if not work[y,x]:continue
  region=int(labels[y,x]);todo=[(y,x)];work[y,x]=False;edge=[];count=0
  while todo:
   yy,xx=todo.pop();count+=1;boundary=False
   for dy,dx in [(0,1),(0,-1),(1,0),(-1,0)]:
    ny,nx=yy+dy,xx+dx
    if not(0<=ny<hh and 0<=nx<ww):boundary=True;continue
    if work[ny,nx]:work[ny,nx]=False;todo.append((ny,nx))
    elif not fine[ny,nx]:boundary=True
   if boundary:edge.append((xx,yy))
  if region and 15<count<8000:
   p=hull(edge)
   if len(p)>2:cells[region].append(p)
 count=0;sourcefaces=0
 for ri,pixels in enumerate(regions,1):
  yy,xx=zip(*pixels);component=np.zeros_like(white);component[yy,xx]=True
  # The source black stroke has thickness; its centre is within this fixed
  # one-pixel expansion. Reference geometry itself is never changed.
  component=dilate(component,1)&(raw[:,:,3]>.5)
  loops=boundary_loops(component)
  if not loops:continue
  boundary=max(loops,key=len)
  # Simplify raster stair steps, retain actual lock tips and curved silhouette.
  mid=len(boundary)//2;boundary=rdp(boundary[:mid+1],1.8)[:-1]+rdp(boundary[mid:]+[boundary[0]],1.8)[:-1]
  if len(boundary)<3:continue
  pts=[list(p) for p in boundary];constraints=[(i,(i+1)%len(pts)) for i in range(len(pts))]
  def index(p):
   if pts:
    ds=[math.dist(p,q) for q in pts];k=int(np.argmin(ds))
    if ds[k]<2.4:return k
   pts.append(list(p));return len(pts)-1
  for poly in cells[ri]:
   ids=list(dict.fromkeys(index(p) for p in poly))
   if len(ids)>2:constraints.extend((a,b) for a,b in zip(ids,ids[1:]+ids[:1]) if a!=b)
  try:res=delaunay_2d_cdt([Vector(p) for p in pts],constraints,[],0,.08)
  except Exception:continue
  pp=np.array([v[:] for v in res[0]]);faces=[];expanded_component=dilate(component,1)
  for f in res[2]:
   q=pp[list(f)];x,y=q.mean(0);ix,iy=int(x),int(y)
   if not(0<=ix<ww and 0<=iy<hh and component[iy,ix]):continue
   valid=True
   for a,b in zip(q,np.roll(q,-1,axis=0)):
    for t in [.25,.5,.75]:
     tx,ty=(a*(1-t)+b*t).astype(int)
     if not(0<=tx<ww and 0<=ty<hh and expanded_component[ty,tx]):valid=False;break
    if not valid:break
   if valid:faces.append(tuple(f))
  if not faces:continue
  used=sorted({v for f in faces for v in f});mp={v:k for k,v in enumerate(used)}
  pp=pp[used];faces=[tuple(mp[v] for v in f) for f in faces]
  # A raster corner can join two surface fans at a single point. Split that
  # point before adding thickness so its vertical edge never acquires 4 faces.
  pp=pp.tolist()
  for vi in range(len(pp)):
   incident=[fi for fi,f in enumerate(faces) if vi in f];seen=set();fans=[]
   for fi in incident:
    if fi in seen:continue
    todo=[fi];seen.add(fi);fan=[]
    while todo:
     q=todo.pop();fan.append(q);neighbors=set(faces[q]);neighbors.discard(vi)
     for r in incident:
      if r not in seen and neighbors.intersection(faces[r]):seen.add(r);todo.append(r)
    fans.append(fan)
   for fan in fans[1:]:
    nv=len(pp);pp.append(pp[vi])
    for fi in fan:faces[fi]=tuple(nv if k==vi else k for k in faces[fi])
  pv=[depth_point(name,float(x+x0),float(y),cx) for x,y in pp]
  center=np.mean(pv,0);nx=abs(center[0])/.142**2;ny=abs(center[1]-.008)/.155**2
  # Use the source panel for its visible head region. Adjacent regions overlap
  # under individual locks, rather than projecting a flat card through the head.
  if name in ['Front','Back'] and ny<nx*.58:continue
  if name in ['Left','Right'] and nx<ny*.58:continue
  inward={'Front':Vector((0,.0025,0)),'Back':Vector((0,-.0025,0)),'Left':Vector((-.0025,0,0)),'Right':Vector((.0025,0,0))}[name]
  ec={}
  for f in faces:
   for a,b in zip(f,f[1:]+f[:1]):
    key=tuple(sorted((a,b)));ec.setdefault(key,[]).append((a,b))
  n=len(pv);vs=[tuple(p) for p in pv]+[tuple(p+inward) for p in pv]
  fs=faces+[tuple(v+n for v in reversed(f)) for f in faces]
  for es in ec.values():
   if len(es)==1:
    a,b=es[0];fs.append((a,b,b+n,a+n))
  ob=make('Survivor.Hair.'+name+'.OriginalLock.'+str(ri).zfill(2),vs,fs)
  ob['source_view']=name;ob['source_region']=ri;ob['primary_source_pixel_positions_preserved']=True
  count+=1;sourcefaces+=len(faces)
 records[name]={'source_lock_regions':len(regions),'visible_region_locks_built':count,'source_surface_triangles':sourcefaces}
 print('SOURCE_LOCKS',name,records[name],flush=True)

# One hair object, separate from the body. Closed overlapping locks are retained
# as editable source objects in a hidden collection; no body vertex is joined.
vs=[];fs=[]
for ob in parts:
 offset=len(vs);vs.extend(tuple(v.co) for v in ob.data.vertices);fs.extend(tuple(offset+i for i in p.vertices) for p in ob.data.polygons)
me=bpy.data.meshes.new('Survivor separate hair - source polygon locks');me.from_pydata(vs,[],fs);me.update()
hair=bpy.data.objects.new('Survivor.Hair.Separate_SourceLocks',me);col.objects.link(hair);me.materials.append(mat)
bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me)
audit={'source_sha256':sourcehash,'body_unchanged_during_hair_creation':fingerprint(body)==bodyhash,
 'reference_frames_unchanged':all(fingerprint(o)==hashes[o.name] for o in refs),'source_locks':records,
 'vertices':len(bm.verts),'faces':len(bm.faces),'triangles':sum(len(f.verts)-2 for f in bm.faces),
 'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges),
 'separate_body_and_hair_objects':True,'exact_four_view_polygon_match':False,
 'method':'Original source lock contours and internal grid constraints lifted onto curved head depth; closed inward thickness. Source planes unchanged.'}
bm.free();construction.hide_render=True;construction.hide_viewport=True
for p in me.polygons:p.use_smooth=False
hair['construction']=audit['method'];hair['exact_four_view_polygon_match']=False;hair['body_mesh_separate']=True
for o in S.objects:o.select_set(False)
hair.select_set(True);bpy.context.view_layer.objects.active=hair
(OUT/'source-lock-hair-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
assert audit['body_unchanged_during_hair_creation'] and audit['reference_frames_unchanged']
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'survivor-central-body-hair-work.blend'))
print('SEPARATE_HAIR_SAVED',json.dumps(audit),flush=True)
