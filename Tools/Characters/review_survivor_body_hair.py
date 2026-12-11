"""Render the actual saved, separate hair/body; measure four-view residuals."""
import bpy,bmesh,numpy as np,json,hashlib,math
from pathlib import Path
from mathutils import Vector,kdtree
from mathutils.bvhtree import BVHTree
ROOT=Path(r'F:/Git Repository/Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/SurvivorHair20261211';DEST=OUT/'Review';DEST.mkdir(exist_ok=True)
S=bpy.context.scene;body=bpy.data.objects['Survivor.Body.Central_FourView_Fit'];hair=bpy.data.objects['Survivor.Hair.Separate_SourceLocks']
hair.show_wire=False;body.show_wire=False
refs=[o for o in bpy.data.objects if o.type=='MESH' and ('OriginalPixelStrokes' in o.name or 'OriginalPNG' in o.name or o.name.startswith('Survivor.Hair.Frame.'))]
def digest(o):return hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()+np.array(o.matrix_world,dtype=np.float64).tobytes()).hexdigest()
hashes={o.name:digest(o) for o in refs}
source=bpy.data.images.get('05_survivor_hair_v2.png');P=np.array(source.pixels[:],dtype=np.float32).reshape(724,2172,4)[::-1]
full=bpy.data.images.get('05_survivor.png');F=np.array(full.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1]
masks=np.load(OUT/'hair_source_masks.npz')
VIEWS=[('Front',0,545,280,0,1,(0,-3,0)),('Left',545,1100,815,1,1,(3,0,0)),('Back',1100,1620,1360,0,-1,(0,3,0)),('Right',1620,2172,1905,1,-1,(-3,0,0))]
review=bpy.data.collections.new('07 | FINAL four-view verification cameras');S.collection.children.link(review)
S.render.resolution_percentage=100;S.render.image_settings.file_format='PNG';S.render.film_transparent=True
S.view_settings.view_transform='Standard'
def enum(obj,prop,value):
 valid=[x.identifier for x in obj.bl_rna.properties[prop].enum_items]
 if value not in valid:raise RuntimeError((prop,value,valid))
 setattr(obj,prop,value)
def save_array(name,a):
 h,w=a.shape[:2];im=bpy.data.images.new(name,width=w,height=h,alpha=True);im.pixels.foreach_set(a[::-1].ravel());im.filepath_raw=str(DEST/(name+'.png'));im.file_format='PNG';im.save()
def render(path):
 S.render.filepath=str(path);bpy.ops.render.render(write_still=True)
 im=bpy.data.images.load(str(path),check_existing=False)
 return np.array(im.pixels[:],dtype=np.float32).reshape(S.render.resolution_y,S.render.resolution_x,4)[::-1]
def beauty():
 enum(S.display.shading,'light','STUDIO');enum(S.display.shading,'color_type','MATERIAL')
 S.display.shading.show_cavity=True;S.display.shading.show_shadows=True
hairtree=BVHTree.FromPolygons([v.co[:] for v in hair.data.vertices],[p.vertices[:] for p in hair.data.polygons],all_triangles=False)
bodytree=BVHTree.FromPolygons([v.co[:] for v in body.data.vertices],[p.vertices[:] for p in body.data.polygons],all_triangles=False)
vertices=np.array([v.co[:] for v in hair.data.vertices]);reports={};panels=[]
for name,x0,x1,cx,axis,sign,delta in VIEWS:
 u=((x0+x1)/2-cx)/1750;z=(3270-362)/1750
 target=Vector((u,0,z) if axis==0 else (0,sign*u,z))
 if name=='Back':target.x=-u
 cd=bpy.data.cameras.new('Verify.Hair.'+name);cd.type='ORTHO';cam=bpy.data.objects.new(cd.name,cd);review.objects.link(cam)
 cam.location=target+Vector(delta);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();S.camera=cam
 S.render.resolution_x=x1-x0;S.render.resolution_y=724;cd.ortho_scale=724/1750
 frame=cd.view_frame(scene=S);cd.ortho_scale*=(724/1750)/(max(v.y for v in frame)-min(v.y for v in frame))
 beauty();ra=render(DEST/('hair-'+name.lower()+'.png'))
 # A second actual render encodes hair white and the unchanged head black.
 # This measures visible hair, including correct occlusion by the head.
 hair.color=(1,1,1,1);body.color=(0,0,0,1)
 enum(S.display.shading,'light','FLAT');enum(S.display.shading,'color_type','OBJECT')
 S.display.shading.show_cavity=False;S.display.shading.show_shadows=False
 seg=render(DEST/('hair-'+name.lower()+'-visible-mask.png'))
 actual=(seg[:,:,:3].mean(2)>.75)&(seg[:,:,3]>.5);ref=masks[name]
 intersection=np.count_nonzero(actual&ref);union=np.count_nonzero(actual|ref)
 # Exact original PNG beside a real render, plus a registration overlay.
 src=P[:,x0:x1];bg=np.full_like(src,.04);bg[:,:,3]=1
 left=src*src[:,:,3:4]+bg*(1-src[:,:,3:4]);left[:,:,3]=1
 right=ra*ra[:,:,3:4]+bg*(1-ra[:,:,3:4]);right[:,:,3]=1
 panels.append(np.concatenate([left,right],axis=1))
 overlay=np.full_like(src,.04);overlay[:,:,3]=1
 overlay[ref,:3]=(.08,.70,.92);overlay[actual,:3]=(.95,.25,.12);overlay[ref&actual,:3]=(.72,.74,.76)
 save_array('hair-'+name.lower()+'-overlay',overlay)
 # Compare actual visible mesh-edge midpoints with original stroke centres.
 # Visibility is tested against both real hair and body geometry.
 original=bpy.data.objects['Survivor.Hair.Frame.'+name]
 kd=kdtree.KDTree(len(original.data.vertices))
 for i,v in enumerate(original.data.vertices):
  px=cx+sign*v.co[axis]*1750-x0;py=3270-v.co.z*1750;kd.insert(Vector((px,py,0)),i)
 kd.balance();errors=[];edge_count=0
 eye=Vector(delta).normalized();ray=-eye
 for e in hair.data.edges:
  a,b=vertices[e.vertices[0]],vertices[e.vertices[1]];mid=Vector((a+b)/2);origin=mid+eye*2
  hh=hairtree.ray_cast(origin,ray,4)[0]
  if hh is None or (hh-mid).length>.0012:continue
  bh=bodytree.ray_cast(origin,ray,4)[0]
  if bh is not None and (bh-origin).length<(hh-origin).length-.0003:continue
  px=cx+sign*mid[axis]*1750-x0;py=3270-mid.z*1750
  if not(0<=px<x1-x0 and 0<=py<724):continue
  _,_,d=kd.find(Vector((px,py,0)));errors.append(d);edge_count+=1
 reports[name]={'visible_silhouette_iou':intersection/max(1,union),'silhouette_mismatch_pixels':int(np.count_nonzero(actual^ref)),
  'visible_mesh_edges_sampled':edge_count,'visible_edge_midpoint_mean_distance_to_source_stroke_px':float(np.mean(errors)) if errors else None,
  'visible_edge_midpoint_p95_distance_to_source_stroke_px':float(np.percentile(errors,95)) if errors else None,
  'exact_polygon_size_position_direction_match':False}
 print('VIEW_VERIFIED',name,reports[name],flush=True)
beauty();hair.color=(.25,.29,.34,1);body.color=(.55,.58,.62,1)
save_array('hair-four-view-comparison',np.concatenate(panels,axis=1))

# Whole body and the hair are distinct objects in every saved view.
for name in ['Front','Left','Back','Right']:
 cam=bpy.data.objects['Survivor.FullBody.Compare.'+name];S.camera=cam
 x0,x1={'Front':(0,535),'Left':(540,730),'Back':(740,1245),'Right':(1248,1430)}[name]
 S.render.resolution_x=x1-x0;S.render.resolution_y=1024;cam.data.ortho_scale=1024/550
 frame=cam.data.view_frame(scene=S);cam.data.ortho_scale*=(1024/550)/(max(v.y for v in frame)-min(v.y for v in frame))
 render(DEST/('fullbody-'+name.lower()+'.png'))
cd=bpy.data.cameras.new('Verify.Head.ThreeQuarter');cd.type='ORTHO';cd.ortho_scale=.43
cam=bpy.data.objects.new(cd.name,cd);review.objects.link(cam);cam.location=(.6,-.9,2.05);cam.rotation_euler=(Vector((0,0,1.68))-cam.location).to_track_quat('-Z','Y').to_euler();S.camera=cam
S.render.resolution_x=800;S.render.resolution_y=800;render(DEST/'head-three-quarter.png')
health={}
for ob in [body,hair]:
 bm=bmesh.new();bm.from_mesh(ob.data);health[ob.name]={'vertices':len(bm.verts),'triangles':sum(len(f.verts)-2 for f in bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges)};bm.free()
audit={'source_frames_unchanged':all(digest(o)==hashes[o.name] for o in refs),'original_frame_hashes':hashes,
 'body_and_hair_separate':body.data!=hair.data,'mesh_health':health,'hair_four_views':reports,
 'exact_four_view_polygon_match':False,'status':'Central geometry edited, references untouched. Four-view residuals remain; not an exact-match completion.'}
(OUT/'final-body-hair-verification.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  sp=area.spaces.active;sp.region_3d.view_location=(0,0,1.67);sp.region_3d.view_distance=.8
  sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y');sp.region_3d.view_perspective='ORTHO'
for o in S.objects:o.select_set(False)
hair.select_set(True);bpy.context.view_layer.objects.active=hair
S['exact_four_view_polygon_match']=False
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'survivor-body-separate-hair.blend'))
print('BODY_HAIR_REVIEW_SAVED',json.dumps(audit),flush=True)
