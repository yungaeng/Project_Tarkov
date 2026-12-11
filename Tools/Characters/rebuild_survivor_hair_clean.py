"""Fresh closed, faceted survivor hair locks; preserve body, head and references.

Uses original major black-stroke lock boundaries, not the rejected hair geometry.
No Boolean or projected fine-grid shells. Each lock has a raised ridge and a
closed inward surface; a separate closed scalp follows the current head.
"""
import bpy,bmesh,numpy as np,json,math,ast,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(r'F:/Git Repository/Project_Tarkov')
BASE=ROOT/'Assets/ArtSource/Characters/RemainingFourView20261211/Survivor'
OUT=ROOT/'Assets/ArtSource/Characters/SurvivorHairRebuild20261211';OUT.mkdir(exist_ok=True)
audit=json.loads((BASE/'construction-audit.json').read_text(encoding='utf-8'))
with bpy.data.libraries.load(str(BASE/'survivor-fourview-work.blend'),link=False) as (src,dst):dst.scenes=src.scenes
S=dst.scenes[0];S.name='SURVIVOR | Hair rebuilt from original lock outlines'
PARTS=next(c for c in S.collection.children if 'Separate body' in c.name)
body=next(o for o in PARTS.objects if '.Body' in o.name);head=next(o for o in PARTS.objects if '.Head' in o.name)
oldhair=next(o for o in PARTS.objects if '.Hair' in o.name)
def digest(o):return hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()+np.array(o.matrix_world,dtype=np.float64).tobytes()).hexdigest()
preserved={o.name:digest(o) for o in S.objects if o.type=='MESH' and o!=oldhair}
source=ROOT/'docs/img/새 폴더/05_survivor_hair_v2.png';im=bpy.data.images.load(str(source),check_existing=False);im.pack();im.use_fake_user=True
w,h=im.size;P=np.array(im.pixels[:],dtype=np.float32).reshape(h,w,4)[::-1]
for file,names in [('build_medic_fourview.py',['dilate']),('trace_hair_design_surfaces.py',['rdp','boundary_loops'])]:
 for node in ast.parse((ROOT/'Tools/Characters'/file).read_text(encoding='utf-8')).body:
  if isinstance(node,ast.FunctionDef) and node.name in names:exec(compile(ast.Module(body=[node],type_ignores=[]),file,'exec'))
VIEWS=[('Front',0,545,280),('Left',545,1100,815),('Back',1100,1620,1360),('Right',1620,2172,1905)]
SCALE=1850.;ANCHOR=3380.;hc=np.array([v.co[:] for v in head.data.vertices]);top=hc[:,2].max();cy=(hc[:,1].min()+hc[:,1].max())/2
rx=max(abs(hc[:,0]).max()+.006,.105);ry=(hc[:,1].max()-hc[:,1].min())/2+.008;zc=top-.105;rz=top+.009-zc
headtree=BVHTree.FromPolygons([v.co[:] for v in head.data.vertices],[f.vertices[:] for f in head.data.polygons])
mat=bpy.data.materials.new('Survivor rebuilt hair | neutral clay');mat.use_nodes=True;mat.diffuse_color=(.28,.34,.40,1)
bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Base Color'].default_value=(.28,.34,.40,1);bs.inputs['Roughness'].default_value=.8
vertices=[];faces=[];lockrecords=[]
def add(vs,fs):
 n=len(vertices);vertices.extend(tuple(v) for v in vs);faces.extend(tuple(n+i for i in f) for f in fs)
def map_point(n,px,py,cx):
 u=(px-cx)/SCALE;z=(ANCHOR-py)/SCALE;zz=(z-zc)/rz
 if n in ('Front','Back'):
  x=u if n=='Front' else -u;s=-1 if n=='Front' else 1;y=cy+s*ry*math.sqrt(max(.025,1-(x/rx)**2-zz**2))
  hit=headtree.ray_cast(Vector((x,s*2,z)),Vector((0,-s,0)),4)[0]
  if hit is not None:y=min(y,hit.y-.0035) if s<0 else max(y,hit.y+.0035)
 else:
  y=u if n=='Left' else -u;s=1 if n=='Left' else -1;x=s*rx*math.sqrt(max(.025,1-((y-cy)/ry)**2-zz**2))
  hit=headtree.ray_cast(Vector((s*2,y,z)),Vector((-s,0,0)),4)[0]
  if hit is not None:x=max(x,hit.x+.0035) if s>0 else min(x,hit.x-.0035)
  # Keep the exact side projection, while wrapping the lock outside the face
  # opening in the independent front drawing.
  if y<cy:
   row=int(np.clip(round(ANCHOR-z*SCALE),0,h-1));front=P[row,:545,3]>.5;xx=np.flatnonzero(front)
   if len(xx):
    actual=280+x*SCALE;side=xx[xx>280] if s>0 else xx[xx<280]
    if len(side) and not front[int(np.clip(round(actual),0,544))]:x=(side[np.argmin(abs(side-actual))]-280)/SCALE
  else:
   row=int(np.clip(round(ANCHOR-z*SCALE),0,h-1));rear=P[row,1100:1620,3]>.5;xx=np.flatnonzero(rear)+1100
   actual=1360-x*SCALE;side=xx[xx<1360] if s>0 else xx[xx>1360]
   if len(side) and not rear[int(np.clip(round(actual)-1100,0,519))]:x=(1360-side[np.argmin(abs(side-actual))])/SCALE
 return Vector((x,y,z))

# The inner hair cover uses the actual preserved head faces. A guessed
# ellipsoid cannot guarantee clearance against this head's faceted skull.
def covered(p,normal):
 if p.z>top-.075:return True
 if p.z<top-.235:return False
 if abs(normal.x)>abs(normal.y):n='Left' if normal.x>0 else 'Right'
 else:n='Front' if normal.y<0 else 'Back'
 _,x0,x1,cx=next(v for v in VIEWS if v[0]==n)
 u=p.x if n=='Front' else -p.x if n=='Back' else p.y if n=='Left' else -p.y
 px=int(round(cx+u*SCALE));py=int(round(ANCHOR-p.z*SCALE))
 if not (x0<=px<x1 and 0<=py<h):return False
 return bool(P[max(0,py-2):min(h,py+3),max(x0,px-2):min(x1,px+3),3].max()>.5)
bm=bmesh.new();bm.from_mesh(head.data)
bmesh.ops.triangulate(bm,faces=list(bm.faces))
bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=1,use_grid_fill=True)
bm.normal_update();surface=[]
for f in bm.faces:
 c=f.calc_center_median()
 if covered(c,f.normal):surface.append(f)
used={v for f in surface for v in f.verts};order=list(used);lookup={v:i for i,v in enumerate(order)}
cv=[tuple(v.co+v.normal*.0045) for v in order];cf=[tuple(lookup[v] for v in f.verts) for f in surface]
iv=[tuple(v.co+v.normal*.0015) for v in order]
# A raster-derived hairline can leave two face fans touching at a single
# vertex. Split those fans before thickness so the side edge stays manifold.
for vi in range(len(cv)):
 incident=[fi for fi,f in enumerate(cf) if vi in f];pending=set(incident);fans=[]
 while pending:
  todo=[pending.pop()];fan=[]
  while todo:
   fi=todo.pop();fan.append(fi);neighbors=set(cf[fi])-{vi}
   for fj in list(pending):
    if neighbors&(set(cf[fj])-{vi}):pending.remove(fj);todo.append(fj)
  fans.append(fan)
 for fan in fans[1:]:
  j=len(cv);cv.append(cv[vi]);iv.append(iv[vi])
  for fi in fan:cf[fi]=tuple(j if v==vi else v for v in cf[fi])
nv=len(cv);cv.extend(iv)
ec={}
for f in cf:
 for a,b in zip(f,f[1:]+f[:1]):ec[tuple(sorted((a,b)))]=ec.get(tuple(sorted((a,b))),0)+1
cf.extend(tuple(i+nv for i in reversed(f)) for f in cf[:])
for (a,b),count in ec.items():
 if count==1:cf.append((a,b,b+nv,a+nv))
bm.free();add(cv,cf)
for n,x0,x1,cx in VIEWS:
 raw=P[:,x0:x1];white=(raw[:,:,3]>.5)&(raw[:,:,:3].mean(2)>.13);work=white.copy();regions=[]
 for y,x in zip(*np.where(work)):
  if not work[y,x]:continue
  todo=[(y,x)];work[y,x]=False;pix=[]
  while todo:
   yy,xx=todo.pop();pix.append((yy,xx))
   for dy,dx in [(0,1),(1,0),(0,-1),(-1,0)]:
    ny,nx=yy+dy,xx+dx
    if 0<=ny<h and 0<=nx<x1-x0 and work[ny,nx]:work[ny,nx]=False;todo.append((ny,nx))
  if 70<len(pix)<30000:regions.append(pix)
 built=0
 for region,pix in enumerate(regions):
  yy,xx=zip(*pix);mask=np.zeros_like(white);mask[yy,xx]=True;mask=dilate(mask,1)&(raw[:,:,3]>.5);loops=boundary_loops(mask)
  if not loops:continue
  loop=max(loops,key=len);mid=len(loop)//2;loop=rdp(loop[:mid+1],3.)[:-1]+rdp(loop[mid:]+[loop[0]],3.)[:-1]
  if len(loop)<3:continue
  outer=[map_point(n,x+x0,y,cx) for x,y in loop];center=sum(outer,Vector())/len(outer)
  normal=Vector((center.x/rx**2,(center.y-cy)/ry**2,(center.z-zc)/rz**2)).normalized()
  # Each original contour becomes a closed raised volume around the skull.
  # Boundaries sit on the shared head volume, with a true raised central ridge.
  surface_center=map_point(n,float(np.mean(xx)+x0),float(np.mean(yy)),cx)
  ridge=surface_center+normal*.006;inner=[p-normal*.002 for p in outer];nn=len(outer)
  vs=outer+[ridge]+inner+[surface_center-normal*.003];fs=[]
  for j in range(nn):
   q=(j+1)%nn;fs.extend([(j,q,nn),(nn+1+j,2*nn+1,nn+1+q),(j,nn+1+j,nn+1+q,q)])
  add(vs,fs);built+=1;lockrecords.append({'view':n,'source_region':region,'boundary_points':nn,'centroid_source_pixels':[float(np.mean(xx)+x0),float(np.mean(yy))]})
 print('FRESH_VOLUME_LOCKS',n,built,flush=True)
me=bpy.data.meshes.new('Survivor hair | fresh closed ridged locks');me.from_pydata(vertices,[],faces);me.update();me.materials.append(mat)
hair=bpy.data.objects.new('Survivor.Hair.Rebuilt_From_Original',me);PARTS.objects.link(hair)
bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
for f in me.polygons:f.use_smooth=False
cover_tree=BVHTree.FromPolygons([v.co[:] for v in me.vertices],[f.vertices[:] for f in me.polygons])
local_patches=[]
for f in head.data.polygons:
 if covered(f.center,f.normal) and cover_tree.ray_cast(f.center+f.normal*.0001,f.normal,.02)[0] is None:local_patches.append(f)
if local_patches:
 vs=[v.co[:] for v in me.vertices];fs=[tuple(f.vertices) for f in me.polygons]
 for f in local_patches:
  off=len(vs);nn=len(f.vertices);points=[head.data.vertices[i].co for i in f.vertices]
  vs.extend(tuple(p+f.normal*.0045) for p in points);vs.extend(tuple(p+f.normal*.0015) for p in points)
  fs.extend([tuple(off+i for i in range(nn)),tuple(off+nn+i for i in reversed(range(nn)))])
  fs.extend((off+i,off+nn+i,off+nn+(i+1)%nn,off+(i+1)%nn) for i in range(nn))
  # Original quads can be non-planar. Bridge their central diagonal with a
  # small closed patch in the measured face plane as well.
  normal=f.normal;axis=normal.cross(Vector((0,0,1)))
  if axis.length<.1:axis=normal.cross(Vector((0,1,0)))
  axis.normalize();other=normal.cross(axis).normalized();off=len(vs);nn=8
  for depth in [.0045,.0015]:
   for j in range(nn):
    a=2*math.pi*j/nn;vs.append(tuple(f.center+normal*depth+.004*(axis*math.cos(a)+other*math.sin(a))))
  fs.extend([tuple(off+i for i in range(nn)),tuple(off+nn+i for i in reversed(range(nn)))])
  fs.extend((off+i,off+nn+i,off+nn+(i+1)%nn,off+(i+1)%nn) for i in range(nn))
 replacement=bpy.data.meshes.new('Survivor hair | head-surface clearance repaired');replacement.from_pydata(vs,[],fs);replacement.update();replacement.materials.append(mat);hair.data=replacement;me=replacement
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
bpy.data.objects.remove(oldhair,do_unlink=True)
assert all(digest(bpy.data.objects[n])==d for n,d in preserved.items()),'A preserved body/head/reference changed'
audit['parts']={}
for ob in [body,head,hair]:
 bm=bmesh.new();bm.from_mesh(ob.data);audit['parts'][ob.name]={'vertices':len(bm.verts),'faces':len(bm.faces),'triangles':sum(len(f.verts)-2 for f in bm.faces),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)};bm.free()
audit['hair_rebuilt_from_scratch']=True;audit['previous_hair_geometry_reused']=False;audit['body_head_and_reference_meshes_unchanged']=True;audit['preserved_mesh_hashes']=preserved;audit['new_hair_source_locks']=lockrecords;audit['total_vertices']=sum(d['vertices'] for d in audit['parts'].values());audit['frontal_hair_opening_cut_from_original_alpha']=False;audit['rendered_from_reloaded_saved_file']=False
hairtree=BVHTree.FromPolygons([v.co[:] for v in me.vertices],[f.vertices[:] for f in me.polygons])
clearance=[]
internal_skipped=[]
for f in head.data.polygons:
 if covered(f.center,f.normal):
  outer=headtree.ray_cast(f.center+f.normal*.08,-f.normal,.16)[0]
  if outer is not None and (outer-f.center).length>.003:
   internal_skipped.append(f.index);continue
  hit=hairtree.ray_cast(f.center+f.normal*.0001,f.normal,.02)[0]
  clearance.append({'head_face':f.index,'outer_cover_found':hit is not None,'distance_m':(hit-f.center).length if hit is not None else None})
audit['scalp_uses_actual_unchanged_head_surface']=True;audit['head_surface_clearance_samples']=clearance;audit['head_surface_clearance_failures']=sum(not x['outer_cover_found'] for x in clearance)
audit['occluded_internal_head_faces_excluded_from_visible_clearance']=internal_skipped
audit['local_head_face_coverage_repairs']=[f.index for f in local_patches]
(OUT/'construction-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
bpy.data.libraries.write(str(OUT/'survivor-fourview-work.blend'),{S},fake_user=True,compress=True)
print('FRESH_HAIR_SAVED',json.dumps(audit['parts']),flush=True)
