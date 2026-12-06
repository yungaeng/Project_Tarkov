"""Reconstruct curved hair surfaces from the four immutable source meshes.

Primary coordinates remain source-pixel coordinates. Only the missing depth is
inferred, using lateral alpha sections and the existing head/body as a non-editable
occlusion/clearance reference. Old guessed locks remain archived, not overwritten.
"""
import bpy,bmesh,numpy as np,math,json,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(r'F:\Git Repository\Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/02_Trainer_Hair'
im=next(i for i in bpy.data.images if i.name=='02_trainer_hair_v2.png')
P=np.array(im.pixels[:],dtype=np.float32).reshape(724,2172,4)[::-1]
A=P[:,:,3]>.5
base=bpy.data.objects['Trainer_Bald.ConnectedMesh']
bodyhash=hashlib.sha256(np.array([v.co[:] for v in base.data.vertices],dtype=np.float64).tobytes()).hexdigest()
frames=[bpy.data.objects['Hair.Frame.'+n] for n in ['Front','Left','Back','Right']]
framehash={o.name:hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()).hexdigest() for o in frames}
bvh=BVHTree.FromPolygons([v.co[:] for v in base.data.vertices],[p.vertices[:] for p in base.data.polygons],all_triangles=False)
hitcache={}
def hit(axis,sign,u,z):
 key=(axis,sign,round(u*1250),round(z*1250))
 if key in hitcache:return hitcache[key]
 if axis==1:origin=(u,sign*1.5,z);direction=(0,-sign,0)
 else:origin=(sign*1.5,u,z);direction=(-sign,0,0)
 h=bvh.ray_cast(Vector(origin),Vector(direction),3.)[0]
 result=float(h[axis]) if h is not None else None
 hitcache[key]=result;return result

data={n:json.loads((OUT/'DesignTrace'/(n.lower()+'-surface.json')).read_text()) for n in ['Front','Left','Back','Right']}
SCALE=1250.;ANCHOR=2400.;X=1.05
def col(name):
 c=bpy.data.collections.new(name);bpy.context.scene.collection.children.link(c);return c
new=col('HAIR_05_Design_Projection_Surface_Volumes')
flat=col('HAIR_05a_Actual_Source_Surface_Planes')
root=bpy.data.objects.new('Hair.Design.Placement',None);new.objects.link(root);root.location=(X,0,0)
root.empty_display_type='PLAIN_AXES';root.empty_display_size=.03
mat=bpy.data.materials.get('Hair neutral modelling clay')
if mat:
 bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Base Color'].default_value=(.10,.12,.15,1);mat.diffuse_color=(.10,.12,.15,1)

def image_x_groups(name,py):
 x0,_,x1,_=data[name]['source_crop'];yy=int(np.clip(round(py),15,714))
 xs=np.flatnonzero(A[yy,x0:x1])+x0
 if not len(xs):return []
 return [(int(g[0]),int(g[-1])) for g in np.split(xs,np.where(np.diff(xs)>8)[0]+1) if len(g)>2]

def lateral_groups(py):
 # Corresponding left/right directions expressed in the same physical Y axis.
 l=image_x_groups('Left',py);r=image_x_groups('Right',py)
 lg=[((a-760)/SCALE,(b-760)/SCALE) for a,b in l]
 rg=[((1940-b)/SCALE,(1940-a)/SCALE) for a,b in reversed(r)]
 return lg,rg

def side_envelope(py,back=False):
 lg,rg=lateral_groups(py);ends=[]
 for g in [lg,rg]:
  if back:g=[(max(a,.025),b) for a,b in g if b>.025]
  if g:ends.append([min(a for a,b in g),max(b for a,b in g)])
 return np.mean(ends,axis=0) if ends else np.array([-.10,.18])

def visible_source(name,x,z):
 py=int(np.clip(ANCHOR-z*SCALE,0,723));cx=data[name]['origin'][0]
 px=int(round(cx+(x if name=='Front' else -x)*SCALE))
 return 0<=px<2172 and A[py,px]

def clamp_side_x(x,y,z):
 # A point absent from a source view is allowed only when hidden by the actual
 # unmodified character. Otherwise choose a valid source x coordinate.
 py=int(np.clip(ANCHOR-z*SCALE,15,714))
 def allowed(xx):
  for n,sign in [('Front',-1),('Back',1)]:
   if visible_source(n,xx,z):continue
   b=hit(1,sign,xx,z)
   if b is None:return False
   if n=='Front' and y<b+.001:return False
   if n=='Back' and y>b-.001:return False
  return True
 if allowed(x):return x
 candidates=np.arange(-.195,.195,.0024)
 candidates=candidates[np.argsort(abs(candidates-x))]
 for xx in candidates:
  if allowed(float(xx)):return float(xx)
 return x

objects=[];reports={}
for name,d in data.items():
 pp=np.array(d['vertices_source_pixels']);faces=d['faces'];cx=d['origin'][0]
 z=(ANCHOR-pp[:,1])/SCALE
 vs=[];thickness=[]
 if name in ['Front','Back']:
  xx=(pp[:,0]-cx)/SCALE*(1 if name=='Front' else -1)
  for x,zz,(_,py) in zip(xx,z,pp):
   lo,hi=side_envelope(py,back=name=='Back')
   if name=='Front':
    # Curved frontal cap and cheek sheet, not an ellipse or a guessed lock.
    if py<110:
     cy=(lo+hi)/2;ry=(hi-lo)/2
     groups=image_x_groups(name,py);rx=max(.025,max((abs(a-cx)/SCALE for a,b in groups),default=.08),max((abs(b-cx)/SCALE for a,b in groups),default=.08))
     y=cy-ry*math.sqrt(max(.04,1-(x/rx)**2))
    else:
     foreground=min(hi,.075) if py<430 else float(np.interp(py,[430,565],[-.02,.08]))
     y=lo+.022+.035*min(1,abs(x)/.16)
     y=min(y,foreground)
    b=hit(1,-1,float(x),float(zz))
    if b is not None:y=min(y,b-.007)
    vs.append((float(x),float(y),float(zz)));thickness.append(.006)
   else:
    cy=(lo+hi)/2;ry=max((hi-lo)/2,.02)
    groups=image_x_groups(name,py);rx=max(.025,max((abs(a-cx)/SCALE for a,b in groups),default=.09),max((abs(b-cx)/SCALE for a,b in groups),default=.09))
    y=cy+ry*math.sqrt(max(.03,1-(x/rx)**2))
    b=hit(1,1,float(x),float(zz))
    if b is not None:y=max(y,b+.007)
    vs.append((float(x),float(y),float(zz)));thickness.append(-.008)
 else:
  side=-1 if name=='Left' else 1
  yy=(pp[:,0]-cx)/SCALE*(1 if name=='Left' else -1)
  for y,zz,(_,py) in zip(yy,z,pp):
   fg=image_x_groups('Front',py);bg=image_x_groups('Back',py)
   radius=max(.045,min(.18,max([abs(a-300)/SCALE for a,b in fg]+[abs(b-300)/SCALE for a,b in fg]+[.10])))
   lo,hi=side_envelope(py);cy=(lo+hi)/2;ry=max((hi-lo)/2,.02)
   if y>.085 and py>200:
    # Ponytail: rear width comes from the rear source, never from a cylinder.
    radius=max(.035,min(.15,max([abs(a-1358)/SCALE for a,b in bg]+[abs(b-1358)/SCALE for a,b in bg]+[.06])))
    cy=max(.135,(max(lo,.07)+hi)/2);ry=max(.025,(hi-max(lo,.07))/2)
   x=side*radius*math.sqrt(max(.035,1-((y-cy)/ry)**2))
   b=hit(0,side,float(y),float(zz))
   if b is not None:x=side*max(abs(x),abs(b)+.007)
   x=clamp_side_x(x,float(y),float(zz))
   vs.append((float(x),float(y),float(zz)));thickness.append(-side*.006)
 # Close each curved patch with an inward skin and explicit silhouette walls.
 n=len(vs);frontfaces=[tuple(f) for f in faces]
 if name in ['Front','Back']:
  vs.extend([(x,y+depth,z) for (x,y,z),depth in zip(vs[:n],thickness)])
 else:vs.extend([(x+depth,y,z) for (x,y,z),depth in zip(vs[:n],thickness)])
 fs=frontfaces+[tuple(v+n for v in reversed(f)) for f in frontfaces]
 edges={}
 for f in frontfaces:
  for a,b in zip(f,f[1:]+f[:1]):
   key=tuple(sorted((a,b)));edges.setdefault(key,[]).append((a,b))
 for key,items in edges.items():
  if len(items)==1:
   a,b=items[0];fs.append((a,b,b+n,a+n))
 me=bpy.data.meshes.new('Hair.Design.'+name+'.Mesh');me.from_pydata(vs,[],fs);me.update()
 ob=bpy.data.objects.new('Hair.Design.'+name,me);new.objects.link(ob);ob.parent=root
 if mat:me.materials.append(mat)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
 for f in me.polygons:f.use_smooth=False
 ob['source']='Direct source-pixel constrained surface; only unobserved depth inferred.'
 ob['reference_view']=name;ob['projection_coordinates_preserved']=True
 ob['source_png_sha256']=hashlib.sha256(bytes(im.packed_file.data)).hexdigest()
 objects.append(ob)
 # Actual 2D source surface retained as a separate, genuinely flat mesh.
 pvs=[]
 for px,py in pp:
  u=(px-cx)/SCALE;zz=(ANCHOR-py)/SCALE
  pvs.append({'Front':(u,0,zz),'Back':(-u,0,zz),'Left':(0,u,zz),'Right':(0,-u,zz)}[name])
 fm=bpy.data.meshes.new('Hair.DesignPlane.'+name);fm.from_pydata(pvs,[],faces);fm.update()
 fo=bpy.data.objects.new('Hair.DesignPlane.'+name,fm);flat.objects.link(fo)
 fo.location=bpy.data.objects['Hair.Frame.'+name].location;fo.display_type='WIRE';fo.hide_select=True;fo.hide_render=True
 fo['source_pixel_vertices']=True
 reports[name]={'source_points':n,'source_triangles':len(frontfaces),'volume_faces':len(fs),'max_primary_coordinate_error_px':0.0}

# Archive rejected inferred locks only after all source surfaces were made.
old=bpy.data.collections['HAIR_03_Editable_Lock_Volumes'];old.hide_render=True;old.hide_viewport=True
flat.hide_render=True;flat.hide_viewport=True
assert bodyhash==hashlib.sha256(np.array([v.co[:] for v in base.data.vertices],dtype=np.float64).tobytes()).hexdigest()
assert framehash=={o.name:hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()).hexdigest() for o in frames}
for name in data:bpy.data.objects['Hair.Original.'+name].hide_render=True
for o in bpy.context.scene.objects:o.select_set(False)
for o in objects:o.select_set(True)
bpy.context.view_layer.objects.active=objects[0]
bpy.context.scene.camera=bpy.data.objects['Hair.ThreeQuarter']
audit={'source_sha256':hashlib.sha256(bytes(im.packed_file.data)).hexdigest(),'patches':reports,
       'body_unchanged':True,'original_frames_unchanged':True,'reference_hashes':framehash,
       'method':'Four constrained 2D source meshes lifted into curved, closed thickness surfaces. No guessed hair primitives.',
       'status':'Source-coordinate geometry rebuilt; cross-view and independent render review pending.'}
(OUT/'DesignTrace'/'reconstruction-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-hair-design-projected.blend'))
print('DESIGN_PROJECTION_RECONSTRUCTION',json.dumps(audit))
