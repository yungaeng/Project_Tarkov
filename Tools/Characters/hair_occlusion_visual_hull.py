"""Occlusion-aware four-blueprint volume, with the actual body as fixed reference.

The solid is the intersection of all four observed silhouettes plus regions
hidden behind the original head/body. No view-specific visibility or texture
billboard is used in the resulting geometry. All blueprints remain immutable.
"""
import bpy,bmesh,numpy as np,math,json,hashlib,time
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\02_Trainer_Hair')
im=next(i for i in bpy.data.images if i.name=='02_trainer_hair_v2.png')
A=np.array(im.pixels[:],dtype=np.float32).reshape(724,2172,4)[::-1,:,3]>.5
base=bpy.data.objects['Trainer_Bald.ConnectedMesh']
bodyhash=hashlib.sha256(np.array([v.co[:] for v in base.data.vertices],dtype=np.float64).tobytes()).hexdigest()
tree=BVHTree.FromPolygons([v.co[:] for v in base.data.vertices],[p.vertices[:] for p in base.data.polygons],all_triangles=False)
step=.002
xs=np.arange(-.206,.2061,step);ys=np.arange(-.205,.301,step);zs=np.arange(1.332,1.9201,step)
nx,ny,nz=len(xs),len(ys),len(zs)
vol=np.zeros((nz,ny,nx),dtype=bool)
xf=np.clip(np.rint(300+xs*1250).astype(int),0,2171);xb=np.clip(np.rint(1358-xs*1250).astype(int),0,2171)
yl=np.clip(np.rint(760+ys*1250).astype(int),0,2171);yr=np.clip(np.rint(1940-ys*1250).astype(int),0,2171)
clearance=.0025
for iz,z in enumerate(zs):
 py=int(np.clip(round(2400-z*1250),0,723))
 front=np.full(nx,np.nan);back=np.full(nx,np.nan);left=np.full(ny,np.nan);right=np.full(ny,np.nan)
 for ix,x in enumerate(xs):
  for sign,target in [(-1,front),(1,back)]:
   h=tree.ray_cast(Vector((x,sign*1.5,z)),Vector((0,-sign,0)),3)[0]
   if h is not None:target[ix]=h.y
 for iy,y in enumerate(ys):
  for sign,target in [(-1,left),(1,right)]:
   h=tree.ray_cast(Vector((sign*1.5,y,z)),Vector((-sign,0,0)),3)[0]
   if h is not None:target[iy]=h.x
 allowed=(A[py,xf][None,:]|(ys[:,None]>front[None,:]))
 allowed&=(A[py,xb][None,:]|(ys[:,None]<back[None,:]))
 allowed&=(A[py,yl][:,None]|(xs[None,:]>left[:,None]))
 allowed&=(A[py,yr][:,None]|(xs[None,:]<right[:,None]))
 inside=(ys[:,None]>=front[None,:]-clearance)&(ys[:,None]<=back[None,:]+clearance)
 vol[iz]=allowed&~inside
 if iz%70==0:print('PROJECTION_VOLUME',iz,'/',nz,flush=True)
# Remove isolated unsupported samples, leaving the actual silhouette constraints.
nb=np.zeros_like(vol,dtype=np.uint8)
for axis in range(3):
 for offset in [-1,1]:nb+=np.roll(vol,offset,axis)
vol&=nb>=2
vol[0]=False;vol[-1]=False;vol[:,0]=False;vol[:,-1]=False;vol[:,:,0]=False;vol[:,:,-1]=False
np.savez_compressed(OUT/'DesignTrace'/'four-view-occupancy.npz',occupancy=vol,x=xs,y=ys,z=zs)

vs=[];fs=[];lookup={};cx=nx+1;cy=ny+1
def vertex(ix,iy,iz):
 key=(iz*cy+iy)*cx+ix
 if key not in lookup:
  lookup[key]=len(vs);vs.append((xs[0]+(ix-.5)*step,ys[0]+(iy-.5)*step,zs[0]+(iz-.5)*step))
 return lookup[key]
directions=[(2,-1,[(0,0,0),(0,0,1),(0,1,1),(0,1,0)]),
 (2,1,[(1,0,0),(1,1,0),(1,1,1),(1,0,1)]),
 (1,-1,[(0,0,0),(1,0,0),(1,0,1),(0,0,1)]),
 (1,1,[(0,1,0),(0,1,1),(1,1,1),(1,1,0)]),
 (0,-1,[(0,0,0),(0,1,0),(1,1,0),(1,0,0)]),
 (0,1,[(0,0,1),(1,0,1),(1,1,1),(0,1,1)])]
for axis,sign,offsets in directions:
 surface=vol&~np.roll(vol,-sign,axis)
 zz,yy,xx=np.where(surface)
 for iz,iy,ix in zip(zz.tolist(),yy.tolist(),xx.tolist()):
  fs.append(tuple(vertex(ix+dx,iy+dy,iz+dz) for dx,dy,dz in offsets))
me=bpy.data.meshes.new('Hair.FourViewSolid.Mesh');me.from_pydata(vs,[],fs);me.update()
col=bpy.data.collections.new('HAIR_06_FourView_Reconstructed_Solid');bpy.context.scene.collection.children.link(col)
ob=bpy.data.objects.new('Hair.FourViewSolid',me);col.objects.link(ob);ob.location.x=1.05
mat=bpy.data.materials.get('Hair neutral modelling clay');me.materials.append(mat)
for o in bpy.context.scene.objects:o.select_set(False)
ob.select_set(True);bpy.context.view_layer.objects.active=ob
bm=bmesh.new();bm.from_mesh(me)
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
for _ in range(4):bmesh.ops.smooth_vert(bm,verts=list(bm.verts),factor=.35,use_axis_x=True,use_axis_y=True,use_axis_z=True)
bm.to_mesh(me);bm.free();me.update()
rawfaces=len(me.polygons)
dec=ob.modifiers.new('Source silhouette low-poly reduction','DECIMATE');dec.ratio=min(1,6500/max(1,rawfaces*2))
bpy.ops.object.modifier_apply(modifier=dec.name)
for p in me.polygons:p.use_smooth=False
for cname in ['HAIR_03_Editable_Lock_Volumes','HAIR_05_Design_Projection_Surface_Volumes']:
 c=bpy.data.collections.get(cname)
 if c:c.hide_viewport=True;c.hide_render=True
for name in ['Front','Left','Back','Right']:bpy.data.objects['Hair.Original.'+name].hide_render=True
bm=bmesh.new();bm.from_mesh(me)
report={'method':'Occlusion-aware intersection of four immutable original alpha silhouettes, outside the fixed original body.',
 'grid_spacing_m':step,'grid_dimensions':[nx,ny,nz],'occupied_samples':int(vol.sum()),'raw_boundary_faces':rawfaces,
 'vertices':len(me.vertices),'faces':len(me.polygons),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),
 'body_unchanged':bodyhash==hashlib.sha256(np.array([v.co[:] for v in base.data.vertices],dtype=np.float64).tobytes()).hexdigest(),
 'status':'Actual solid reconstructed; visible silhouette coverage and render comparison pending.'}
bm.free();ob['method']=report['method'];ob['source_png_sha256']=hashlib.sha256(bytes(im.packed_file.data)).hexdigest()
(OUT/'DesignTrace'/'volume-reconstruction-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
bpy.context.scene.camera=bpy.data.objects['Hair.ThreeQuarter']
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-hair-four-view-solid.blend'))
print('FOUR_VIEW_SOLID',json.dumps(report),flush=True)
