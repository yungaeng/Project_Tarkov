"""Four immutable hair blueprints -> head-occluded volume -> separate low-poly part.

The source bitmaps are never warped. Geometry agreement must be measured after
rendering the actual mesh; retaining source coordinates is not a fit verdict.
"""
import bpy,bmesh,numpy as np,math,json,hashlib,ast,time
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(r'F:/Git Repository/Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/SurvivorHair20261211';OUT.mkdir(parents=True,exist_ok=True)
SOURCE=ROOT/'docs/img/새 폴더/05_survivor_hair_v2.png'
FULL=ROOT/'docs/img/새 폴더/05_survivor.png'
BODY=bpy.data.objects['REFERENCE_HUMAN.Anatomical_LowPoly']
body_hash=hashlib.sha256(np.array([v.co[:] for v in BODY.data.vertices],dtype=np.float64).tobytes()).hexdigest()
S=bpy.data.scenes.new('SURVIVOR HAIR | Four original views')
bpy.context.window.scene=S;S.unit_settings.system='METRIC'
def coll(name):
 c=bpy.data.collections.new(name);S.collection.children.link(c);return c
bodycol=coll('01 | Unchanged body - separate part')
frames=coll('02 | ORIGINAL hair planar mesh frames')
imgs=coll('03 | ORIGINAL unwarped image planes')
haircol=coll('04 | Separate low-poly hair')
review=coll('05 | Four orthographic comparison cameras')
body=BODY.copy();body.name='Survivor.Body.Reference_UNCHANGED';bodycol.objects.link(body)
body.hide_render=False;body.hide_set(False);body.show_wire=False
body.color=(.55,.58,.62,1);body['original_geometry_sha256']=body_hash
im=bpy.data.images.load(str(SOURCE),check_existing=True);im.pack();im.use_fake_user=True
full=bpy.data.images.load(str(FULL),check_existing=True);full.pack();full.use_fake_user=True
W,H=im.size;P=np.array(im.pixels[:],dtype=np.float32).reshape(H,W,4)[::-1]
gray=P[:,:,:3].mean(2)
SHA=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
SCALE=1750.;ANCHOR=3270.
# Uniform scale for every panel; panel origins register the original skull axes.
VIEWS=[('Front',0,545,280,(0,-.33,0)),('Left',545,1100,815,(.33,0,0)),
       ('Back',1100,1620,1360,(0,.33,0)),('Right',1620,2172,1905,(-.33,0,0))]
tree=ast.parse((ROOT/'Tools/Characters/build_medic_fourview.py').read_text(encoding='utf-8'))
for node in tree.body:
 if isinstance(node,ast.FunctionDef) and node.name in ['skeleton','dilate','erode','fill_holes']:
  exec(compile(ast.Module(body=[node],type_ignores=[]),'geometry_helpers','exec'))
def main_component(m):
 work=m.copy();best=[]
 for y,x in zip(*np.where(m)):
  if not work[y,x]:continue
  todo=[(y,x)];work[y,x]=False;group=[]
  while todo:
   yy,xx=todo.pop();group.append((yy,xx))
   for dy,dx in [(1,0),(-1,0),(0,1),(0,-1)]:
    ny,nx=yy+dy,xx+dx
    if 0<=ny<m.shape[0] and 0<=nx<m.shape[1] and work[ny,nx]:work[ny,nx]=False;todo.append((ny,nx))
  if len(group)>len(best):best=group
 out=np.zeros_like(m)
 if best:
  yy,xx=zip(*best);out[yy,xx]=True
 return out
def co(name,x,y,cx):
 u=(x-cx)/SCALE;z=(ANCHOR-y)/SCALE
 return {'Front':(u,0,z),'Left':(0,u,z),'Back':(-u,0,z),'Right':(0,-u,z)}[name]
def mesh(name,vs,fs,col,es=()):
 me=bpy.data.meshes.new(name);me.from_pydata(vs,es,fs);me.update();o=bpy.data.objects.new(name,me);col.objects.link(o);return o
def material(name,c):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,1)
 bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Base Color'].default_value=(*c,1);bs.inputs['Roughness'].default_value=.75
 return m
clay=material('Survivor hair clay',(.22,.26,.31))
masks={};frame_audit={}
for name,x0,x1,cx,loc in VIEWS:
 raw=P[:,x0:x1];mask=main_component(raw[:,:,3]>.5)
 masks[name]=mask
 ink=skeleton((raw[:,:,:3].mean(2)<.94)&(raw[:,:,3]>.5)&dilate(mask,1))
 pts=np.argwhere(ink);ids={tuple(p):i for i,p in enumerate(pts)};es=[]
 for i,(y,x) in enumerate(pts):
  for dy,dx in [(0,1),(1,0),(1,1),(1,-1)]:
   j=ids.get((y+dy,x+dx))
   if j is not None and not(dy and dx and ((y,x+dx) in ids or (y+dy,x) in ids)):es.append((i,j))
 ob=mesh('Survivor.Hair.Frame.'+name,[co(name,x+x0,y,cx) for y,x in pts],[],frames,es)
 ob.location=loc;ob.hide_render=True;ob.hide_select=True;ob.show_in_front=False
 ob.lock_location=(True,)*3;ob.lock_rotation=(True,)*3;ob.lock_scale=(True,)*3
 ob['source_sha256']=SHA;ob['unwarped_source_pixel_vertices']=True;ob['origin']=[cx,ANCHOR];ob['pixels_per_metre']=SCALE
 frame_audit[name]={'vertices':len(pts),'edges':len(es),'crop':[x0,0,x1,H],'origin':[cx,ANCHOR]}
 pix=[(x0,H),(x1,H),(x1,0),(x0,0)]
 ip=mesh('Survivor.Hair.OriginalPNG.'+name,[co(name,x,y,cx) for x,y in pix],[(0,1,2,3)],imgs)
 ip.location=loc;ip.hide_render=True;ip.hide_select=True
 uv=ip.data.uv_layers.new(name='Original source pixels')
 for l,(x,y) in zip(ip.data.loops,pix):uv.data[l.index].uv=(x/W,1-y/H)
 mat=bpy.data.materials.new('Original hair PNG '+name);mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear()
 tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im;em=nt.nodes.new('ShaderNodeEmission');out=nt.nodes.new('ShaderNodeOutputMaterial')
 nt.links.new(tex.outputs['Color'],em.inputs[0]);nt.links.new(em.outputs[0],out.inputs[0]);ip.data.materials.append(mat)
 yy,xx=np.where(mask);frame_audit[name]['alpha_bbox']=[int(xx.min()+x0),int(yy.min()),int(xx.max()+x0),int(yy.max())]
 print('FRAME',name,frame_audit[name],flush=True)
imgs.hide_viewport=True;imgs.hide_render=True;frames.hide_viewport=True;frames.hide_render=True
np.savez_compressed(OUT/'hair_source_masks.npz',**masks)
(OUT/'source-registration.json').write_text(json.dumps({'source':str(SOURCE),'sha256':SHA,'scale':SCALE,'anchor':ANCHOR,'frames':frame_audit},indent=2),encoding='utf-8')

# Sample the head's actual silhouette depth. The source face opening is an
# occlusion constraint, not a hole extruded through the back of the haircut.
bvh=BVHTree.FromPolygons([v.co[:] for v in body.data.vertices],[p.vertices[:] for p in body.data.polygons],all_triangles=False)
step=.00125
xs=np.arange(-.147,.148,step);ys=np.arange(-.155,.157,step);zs=np.arange(1.548,1.811,step)
nx,ny,nz=len(xs),len(ys),len(zs);vol=np.zeros((nz,ny,nx),dtype=bool)
xp={'Front':np.rint(280+xs*SCALE).astype(int),'Back':np.rint(1360-xs*SCALE).astype(int)}
yp={'Left':np.rint(815+ys*SCALE).astype(int),'Right':np.rint(1905-ys*SCALE).astype(int)}
def sample(name,py,indices):
 v=next(v for v in VIEWS if v[0]==name);inds=indices-v[1];ok=(inds>=0)&(inds<v[2]-v[1])
 r=np.zeros(len(indices),dtype=bool)
 if 0<=py<H:r[ok]=masks[name][py,inds[ok]]
 return r
for iz,z in enumerate(zs):
 py=int(round(ANCHOR-z*SCALE));fy=np.full(nx,np.nan);by=np.full(nx,np.nan);lx=np.full(ny,np.nan);rx=np.full(ny,np.nan)
 for ix,x in enumerate(xs):
  for sign,target in [(-1,fy),(1,by)]:
   hit=bvh.ray_cast(Vector((x,sign*2,z)),Vector((0,-sign,0)),4)[0]
   if hit is not None:target[ix]=hit.y
 for iy,y in enumerate(ys):
  for sign,target in [(-1,lx),(1,rx)]:
   hit=bvh.ray_cast(Vector((sign*2,y,z)),Vector((-sign,0,0)),4)[0]
   if hit is not None:target[iy]=hit.x
 allowed=sample('Front',py,xp['Front'])[None,:]|(ys[:,None]>fy[None,:])
 allowed&=sample('Back',py,xp['Back'])[None,:]|(ys[:,None]<by[None,:])
 allowed&=sample('Left',py,yp['Left'])[:,None]|(xs[None,:]<rx[:,None])
 allowed&=sample('Right',py,yp['Right'])[:,None]|(xs[None,:]>lx[:,None])
 inside=(ys[:,None]>=fy[None,:]-.0004)&(ys[:,None]<=by[None,:]+.0004)
 vol[iz]=allowed&~inside
 if iz%50==0:print('HAIR_VOLUME_SLICE',iz,nz,flush=True)
vol[[0,-1]]=False;vol[:,[0,-1]]=False;vol[:,:,[0,-1]]=False
np.savez_compressed(OUT/'reconstructed_occupancy.npz',occupancy=vol,x=xs,y=ys,z=zs)
vs=[];fs=[];lookup={};sx=nx+1;sy=ny+1
def vertex(ix,iy,iz):
 key=(iz*sy+iy)*sx+ix
 if key not in lookup:lookup[key]=len(vs);vs.append((xs[0]+(ix-.5)*step,ys[0]+(iy-.5)*step,zs[0]+(iz-.5)*step))
 return lookup[key]
dirs=[(2,-1,[(0,0,0),(0,0,1),(0,1,1),(0,1,0)]),(2,1,[(1,0,0),(1,1,0),(1,1,1),(1,0,1)]),
      (1,-1,[(0,0,0),(1,0,0),(1,0,1),(0,0,1)]),(1,1,[(0,1,0),(0,1,1),(1,1,1),(1,1,0)]),
      (0,-1,[(0,0,0),(0,1,0),(1,1,0),(1,0,0)]),(0,1,[(0,0,1),(1,0,1),(1,1,1),(0,1,1)])]
for axis,sign,offsets in dirs:
 zz,yy,xx=np.where(vol&~np.roll(vol,-sign,axis))
 for iz,iy,ix in zip(zz.tolist(),yy.tolist(),xx.tolist()):fs.append(tuple(vertex(ix+dx,iy+dy,iz+dz) for dx,dy,dz in offsets))
ob=mesh('Survivor.Hair.Separate_LowPoly',vs,fs,haircol);ob.data.materials.append(clay);ob.color=(.22,.26,.31,1)
for o in S.objects:o.select_set(False)
ob.select_set(True);bpy.context.view_layer.objects.active=ob
bm=bmesh.new();bm.from_mesh(ob.data)
# Discard isolated raster specks; only the connected scalp envelope is retained.
seen=set();components=[]
for v in bm.verts:
 if v in seen:continue
 todo=[v];seen.add(v);group=[]
 while todo:
  q=todo.pop();group.append(q)
  for e in q.link_edges:
   n=e.other_vert(q)
   if n not in seen:seen.add(n);todo.append(n)
 components.append(group)
components.sort(key=len,reverse=True)
if len(components)>1:bmesh.ops.delete(bm,geom=[v for c in components[1:] for v in c],context='VERTS')
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
for _ in range(5):bmesh.ops.smooth_vert(bm,verts=list(bm.verts),factor=.38,use_axis_x=True,use_axis_y=True,use_axis_z=True)
bm.to_mesh(ob.data);bm.free();ob.data.update()
raw=len(ob.data.polygons)
dec=ob.modifiers.new('Preserve four-view silhouette - low-poly','DECIMATE');dec.ratio=min(1,7000/max(1,raw*2));bpy.ops.object.modifier_apply(modifier=dec.name)
for p in ob.data.polygons:p.use_smooth=False
ob['source_sha256']=SHA;ob['construction']='Four original silhouettes intersected with actual head occlusion, then low-poly reduction.'
ob['exact_four_view_polygon_match']='UNVERIFIED: render and edge comparisons required.'
ob['separate_from_body']=True
def aim(cam,target):cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
zmid=(ANCHOR-H/2)/SCALE
for name,x0,x1,cx,loc in VIEWS:
 u=((x0+x1)/2-cx)/SCALE
 target={'Front':(u,0,zmid),'Back':(-u,0,zmid),'Left':(0,u,zmid),'Right':(0,-u,zmid)}[name]
 delta={'Front':(0,-3,0),'Back':(0,3,0),'Left':(3,0,0),'Right':(-3,0,0)}[name]
 cd=bpy.data.cameras.new('Survivor.Hair.Compare.'+name);cd.type='ORTHO'
 cam=bpy.data.objects.new(cd.name,cd);review.objects.link(cam);cam.location=Vector(target)+Vector(delta);aim(cam,target)
 cd.ortho_scale=H/SCALE
cd=bpy.data.cameras.new('Survivor.Hair.ThreeQuarter');cd.type='ORTHO';cd.ortho_scale=.40
cam=bpy.data.objects.new(cd.name,cd);review.objects.link(cam);cam.location=(.6,-.9,2.05);aim(cam,(0,0,1.68));S.camera=cam
S.world=bpy.data.worlds.new('Hair review neutral world');S.world.color=(.10,.10,.10)
try:S.render.engine='BLENDER_WORKBENCH'
except TypeError:pass
S.display.shading.light='STUDIO';S.display.shading.color_type='MATERIAL';S.display.shading.show_cavity=True;S.display.shading.show_shadows=True
S.render.film_transparent=True;S.render.resolution_percentage=100;S.render.resolution_x=724;S.render.resolution_y=724
S.render.image_settings.file_format='PNG';S.view_settings.view_transform='Standard'
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  sp=area.spaces.active;sp.region_3d.view_location=(0,0,1.67);sp.region_3d.view_distance=.8
  sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y');sp.region_3d.view_perspective='ORTHO';sp.overlay.show_extras=False
bm=bmesh.new();bm.from_mesh(ob.data)
audit={'source_sha256':SHA,'body_sha256':body_hash,'body_unchanged':body_hash==hashlib.sha256(np.array([v.co[:] for v in body.data.vertices],dtype=np.float64).tobytes()).hexdigest(),
       'raw_faces':raw,'hair_vertices':len(bm.verts),'hair_faces':len(bm.faces),'hair_triangles':sum(len(f.verts)-2 for f in bm.faces),
       'hair_nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'hair_boundary_edges':sum(e.is_boundary for e in bm.edges),
       'status':'Initial four-view volume; source internal polygon topology has not been fitted.'}
bm.free();(OUT/'construction-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'survivor-hair-fourview.blend'))
print('HAIR_NATIVE_SAVED',json.dumps(audit),flush=True)
