"""Fit accepted medic connectivity to each character's immutable four-view masks.

Preserves the source-cell construction as a separate recoverable native file.
Only generated central body/head geometry and front hair clearance are changed.
Run inside Blender with CHARACTER set. No runtime installation or rigging.
"""
import bpy,bmesh,numpy as np,json,math,ast
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:/Git Repository/Project_Tarkov');NAME=CHARACTER
OUT=ROOT/'Assets/ArtSource/Characters/RemainingFourView20261211'/NAME
audit=json.loads((OUT/'construction-audit.json').read_text(encoding='utf-8'))
with bpy.data.libraries.load(str(OUT/(NAME.lower()+'-fourview-work.blend')),link=False) as (src,dst):dst.scenes=src.scenes
S=dst.scenes[0];PARTS=next(c for c in S.collection.children if 'Separate body' in c.name)
oldbody=next(o for o in PARTS.objects if '.Body' in o.name);oldhead=next(o for o in PARTS.objects if '.Head' in o.name);hair=next(o for o in PARTS.objects if '.Hair' in o.name)
bpy.data.libraries.write(str(OUT/(NAME.lower()+'-source-cell-construction.blend')),{S},fake_user=True,compress=True)
native=ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Hair/medic-final-for-rigging.blend'
with bpy.data.libraries.load(str(native),link=False) as (src,dst):dst.objects=['Medic.Body','Medic.Head']
templates={o.name.split('.')[1]:o for o in dst.objects}
for node in ast.parse((ROOT/'Tools/Characters/build_medic_fourview.py').read_text(encoding='utf-8')).body:
 if isinstance(node,ast.FunctionDef) and node.name in ['dilate','erode','fill_holes']:exec(compile(ast.Module(body=[node],type_ignores=[]),'mask_helpers','exec'))
p=ROOT/'docs/img/새 폴더/04_medic_bald_v2.png';im=bpy.data.images.load(str(p),check_existing=False);a=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1];gray=a[:,:,:3].mean(2)
MV=[('Front',50,505,279),('Left',515,685,600),('Back',740,1210,976),('Right',1220,1390,1305)]
MM={n:fill_holes(erode(dilate(gray[:,x0:x1]>.78,3),3)) for n,x0,x1,cx in MV};TM=np.load(OUT/'body-source-masks.npz')
TV=[(n,*d['crop'][::2],d['origin'][0]) for n,d in audit['body_views'].items()]
# Explicit source landmarks, independently positioned for each target drawing.
source_y=np.array([32,159,197,245,351,430,505,680,923,987],float)
target_y=np.array({'Engineer':[55,195,230,280,378,448,505,684,940,996],
 'Merchant':[70,196,225,285,405,470,522,685,930,984],
 'Survivor':[24,147,180,240,360,430,510,680,930,984]}[NAME],float)
arm_y=np.array({'Engineer':[230,365,500,568],'Merchant':[225,350,485,588],'Survivor':[180,333,468,557]}[NAME],float)
floor=next(iter(audit['body_views'].values()))['origin'][1]
def groups(m,views,n,py):
 _,x0,x1,cx=next(v for v in views if v[0]==n);row=m[n][int(np.clip(round(py),0,1023))]
 xs=np.flatnonzero(row)+x0-cx
 return [(float(g[0])/550,float(g[-1])/550) for g in np.split(xs,np.where(np.diff(xs)>3)[0]+1) if len(g)>2]
def depth(m,views,py):
 a=groups(m,views,'Left',py);b=groups(m,views,'Right',py)
 if not a or not b:return -.06,.06
 return (a[0][0]-b[-1][1])/2,(a[-1][1]-b[0][0])/2
made=[]
for label,old in [('Body',oldbody),('Head',oldhead)]:
 template=templates[label];ob=bpy.data.objects.new(NAME+'.'+label+'.Fitted',template.data.copy());PARTS.objects.link(ob)
 ob.data.materials.clear();ob.data.materials.append(old.data.materials[0]);orig=np.array([v.co[:] for v in ob.data.vertices]);new=orig.copy()
 for i,(x,y,z) in enumerate(orig):
  py=987-z*550;arm=(label=='Body' and 225<py<590 and abs(x)>(.15 if py<450 else .22))
  ty=float(np.interp(py,[197,338,458,550],arm_y)) if arm else float(np.interp(py,source_y,target_y))
  sg=groups(MM,MV,'Front',py);tg=groups(TM,TV,'Front',ty)
  if sg and tg:
   j=min(range(len(sg)),key=lambda j:max(sg[j][0]-x,x-sg[j][1],0));sl,sr=sg[j]
   k=j if len(tg)==len(sg) else min(range(len(tg)),key=lambda k:abs(sum(tg[k])/2-x))
   tl,tr=tg[k];sc=np.clip((tr-tl)/max(sr-sl,.006),.5,2.4)
   new[i,0]=(tl+tr)/2+(x-(sl+sr)/2)*sc
  else:sc=1.
  sa,sb=depth(MM,MV,py);ta,tb=depth(TM,TV,ty)
  if arm:new[i,1]=.015+(y-.015)*np.clip(sc,.65,1.5)
  else:new[i,1]=(ta+tb)/2+(y-(sa+sb)/2)*np.clip((tb-ta)/max(sb-sa,.01),.5,2)
  # Male torsos use the drawn continuous pectoral profile, removing the
  # female template's paired breast indentation while retaining its topology.
  if NAME!='Engineer' and label=='Body' and 210<py<330 and abs(x)<.14 and y<0 and tg:
   central=min(tg,key=lambda r:abs(sum(r)));rx=max((central[1]-central[0])/2,.03);u=np.clip(new[i,0]/rx,-1,1)
   desired=(ta+tb)/2-(tb-ta)/2*math.sqrt(max(0,1-u*u))
   weight=math.sin(math.pi*np.clip((py-210)/120,0,1))*.85
   new[i,1]=new[i,1]*(1-weight)+desired*weight
  new[i,2]=(floor-ty)/550
 # Fair the retarget displacement itself, retaining the template's anatomical
 # volume and avoiding discontinuities where rows change interval count.
 adj=[set() for _ in orig]
 for e in ob.data.edges:
  a,b=e.vertices;adj[a].add(b);adj[b].add(a)
 disp=new-orig
 for _ in range(3):
  nd=disp.copy()
  for i,ns in enumerate(adj):
   if ns and (label=='Head' or orig[i,2]>.96 or abs(orig[i,0])<.23):nd[i]=.7*disp[i]+.3*disp[list(ns)].mean(0)
  disp=nd
 for v,p in zip(ob.data.vertices,orig+disp):v.co=p
 ob.data.update();bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(ob.data);bm.free()
 for f in ob.data.polygons:f.use_smooth=False
 ob['construction']='Accepted medic anatomical connectivity fitted to independent target front/rear intervals, side depths and explicit landmarks.';ob['reference_frames_changed']=False
 made.append(ob);bpy.data.objects.remove(old,do_unlink=True)
body,head=made

# Cut the exact frontal face opening out of the closed hair volumes. The cutter
# is derived from transparent pixels between the two original framing locks.
hs=audit['hair_registration']['uniform_pixels_per_metre'];anchor=audit['hair_registration']['anchor_pixel_y'];hv=audit['hair_registration']['views'][0];_,x0,x1,cx=hv
source=next(i for i in bpy.data.images if i.packed_file and i.name.startswith(next(k for k in audit['sources'] if '_hair_' in k)))
w,h=source.size;H=np.array(source.pixels[:],dtype=np.float32).reshape(h,w,4)[::-1];mask=H[:,:,3]>.5
zmin=min(v.co.z for v in head.data.vertices)+.018;zmax=max(v.co.z for v in head.data.vertices)-.03
rows=[]
for py in range(0,h,5):
 z=(anchor-py)/hs
 if not zmin<z<zmax or mask[py,int(cx)]:continue
 left=np.flatnonzero(mask[py,x0:int(cx)]);right=np.flatnonzero(mask[py,int(cx):x1])
 if not len(left) or not len(right):continue
 l=(left[-1]+x0-cx+1.5)/hs;r=(right[0]-1.5)/hs
 if r-l>.012:rows.append((l,r,z))
if len(rows)>2:
 poly=[(l,z) for l,r,z in rows]+[(r,z) for l,r,z in reversed(rows)];nv=len(poly)
 vs=[(x,y,z) for y in [-1.5,.015] for x,z in poly];fs=[tuple(reversed(range(nv))),tuple(nv+i for i in range(nv))]
 fs.extend((i,(i+1)%nv,(i+1)%nv+nv,i+nv) for i in range(nv))
 me=bpy.data.meshes.new(NAME+'.OriginalFaceOpeningCutter');me.from_pydata(vs,[],fs);me.update();cut=bpy.data.objects.new(me.name,me);PARTS.objects.link(cut)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
 mod=hair.modifiers.new('Original transparent frontal face opening','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cut
 if hasattr(mod,'use_self'):mod.use_self=True
 original_scene=bpy.context.window.scene
 try:
  bpy.context.window.scene=S
  deps=bpy.context.evaluated_depsgraph_get();deps.update();evaluated=hair.evaluated_get(deps);newme=bpy.data.meshes.new_from_object(evaluated,depsgraph=deps);hair.modifiers.remove(mod);hair.data=newme
 finally:bpy.context.window.scene=original_scene
 bpy.data.objects.remove(cut,do_unlink=True)
audit['parts']={}
for ob in [body,head,hair]:
 bm=bmesh.new();bm.from_mesh(ob.data);audit['parts'][ob.name]={'vertices':len(bm.verts),'faces':len(bm.faces),'triangles':sum(len(f.verts)-2 for f in bm.faces),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)};bm.free()
audit['total_vertices']=sum(p['vertices'] for p in audit['parts'].values());audit['body_connectivity']='Medic accepted anatomical topology, independently fitted to target source masks; prior direct cell reconstruction preserved separately.'
audit['frontal_hair_opening_cut_from_original_alpha']=True;audit['rendered_from_reloaded_saved_file']=False
(OUT/'construction-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
bpy.data.libraries.write(str(OUT/(NAME.lower()+'-fourview-work.blend')),{S},fake_user=True,compress=True)
print('FITTED_ANATOMY_AND_FACE_CLEARANCE',NAME,json.dumps(audit['parts']),flush=True)
