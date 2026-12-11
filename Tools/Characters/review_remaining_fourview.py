"""Reload each saved construction scene and render matched source comparisons.

Run inside Blender with CHARACTER set; does not replace the user's current scene.
"""
import bpy,numpy as np,json
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:/Git Repository/Project_Tarkov');NAME=CHARACTER
OUT=ROOT/'Assets/ArtSource/Characters/RemainingFourView20261211'/NAME
if 'REVIEW_ROOT' in globals():OUT=Path(REVIEW_ROOT)
audit=json.loads((OUT/'construction-audit.json').read_text(encoding='utf-8'))
with bpy.data.libraries.load(str(OUT/(NAME.lower()+'-fourview-work.blend')),link=False) as (src,dst):dst.scenes=src.scenes
S=dst.scenes[0];DEST=OUT/'Review';DEST.mkdir(exist_ok=True)
parts=[o for o in S.objects if o.type=='MESH' and any(o.name in k or k in o.name for k in audit['parts']) and not o.hide_render]
# The model meshes are the three meshes outside the hidden reference collection.
parts=[o for o in S.objects if o.type=='MESH' and not o.hide_render]
cams={n:next(o for o in S.objects if o.type=='CAMERA' and '.Review.'+n in o.name) for n in ['Front','Left','Back','Right','Oblique']}
source=next(i for i in bpy.data.images if i.packed_file and i.name.startswith(next(k for k in audit['sources'] if 'bald' in k or NAME=='Survivor' and k=='05_survivor.png')))
w,h=source.size;P=np.array(source.pixels[:],dtype=np.float32).reshape(h,w,4)[::-1]
def save(n,a):
 h,w=a.shape[:2];im=bpy.data.images.new(NAME+n,width=w,height=h,alpha=True);im.pixels.foreach_set(a[::-1].ravel());im.filepath_raw=str(DEST/n);im.file_format='PNG';im.save()
panels=[]
hair=next(o for o in parts if '.Hair' in o.name);body=next(o for o in parts if '.Body' in o.name)
hair.hide_render=True
for n in ['Front','Left','Back','Right']:
 d=audit['body_views'][n];x0,_,x1,_=d['crop'];cx,floor=d['origin'];u=((x0+x1)/2-cx)/550;z=(floor-512)/550
 target=Vector((u if n=='Front' else -u,0,z)) if n in ['Front','Back'] else Vector((0,u if n=='Left' else -u,z))
 delta={'Front':(0,-5,0),'Back':(0,5,0),'Left':(5,0,0),'Right':(-5,0,0)}[n]
 cam=cams[n];cam.location=target+Vector(delta);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();S.camera=cam
 S.render.resolution_x=x1-x0;S.render.resolution_y=1024;S.render.resolution_percentage=100;cam.data.ortho_scale=1024/550
 fr=cam.data.view_frame(scene=S);cam.data.ortho_scale*=(1024/550)/(max(v.y for v in fr)-min(v.y for v in fr))
 S.render.filepath=str(DEST/(n.lower()+'.png'));bpy.ops.render.render(write_still=True,scene=S.name)
 im=bpy.data.images.load(S.render.filepath,check_existing=False);a=np.array(im.pixels[:],dtype=np.float32).reshape(1024,x1-x0,4)[::-1]
 src=P[:,x0:x1];bg=np.full_like(a,.08);bg[:,:,3]=1
 left=src*src[:,:,3:4]+bg*(1-src[:,:,3:4]);left[:,:,3]=1
 right=a*a[:,:,3:4]+bg*(1-a[:,:,3:4]);right[:,:,3]=1
 save(n.lower()+'-reference-vs-mesh.png',np.concatenate([left,right],1))
 panels.append(np.concatenate([left,right],1));print('RENDERED',NAME,n,flush=True)
hair.hide_render=False
hairsource=next(i for i in bpy.data.images if i.packed_file and i.name.startswith(next(k for k in audit['sources'] if '_hair_' in k)))
hw,hh=hairsource.size;HP=np.array(hairsource.pixels[:],dtype=np.float32).reshape(hh,hw,4)[::-1]
reg=audit['hair_registration'];hs=reg['uniform_pixels_per_metre'];anchor=reg['anchor_pixel_y']
for n,x0,x1,cx in reg['views']:
 u=((x0+x1)/2-cx)/hs;z=(anchor-hh/2)/hs
 target=Vector((u if n=='Front' else -u,0,z)) if n in ['Front','Back'] else Vector((0,u if n=='Left' else -u,z))
 delta={'Front':(0,-5,0),'Back':(0,5,0),'Left':(5,0,0),'Right':(-5,0,0)}[n]
 cam=cams[n];cam.location=target+Vector(delta);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();S.camera=cam
 S.render.resolution_x=x1-x0;S.render.resolution_y=hh;cam.data.ortho_scale=hh/hs
 fr=cam.data.view_frame(scene=S);cam.data.ortho_scale*=(hh/hs)/(max(v.y for v in fr)-min(v.y for v in fr))
 S.render.filepath=str(DEST/('hair-'+n.lower()+'.png'));bpy.ops.render.render(write_still=True,scene=S.name)
 im=bpy.data.images.load(S.render.filepath,check_existing=False);a=np.array(im.pixels[:],dtype=np.float32).reshape(hh,x1-x0,4)[::-1]
 src=HP[:,x0:x1];bg=np.full_like(a,.08);bg[:,:,3]=1
 left=src*src[:,:,3:4]+bg*(1-src[:,:,3:4]);left[:,:,3]=1;right=a*a[:,:,3:4]+bg*(1-a[:,:,3:4]);right[:,:,3]=1
 save('hair-'+n.lower()+'-reference-vs-mesh.png',np.concatenate([left,right],1))
 print('HAIR_RENDERED',NAME,n,flush=True)
S.camera=cams['Oblique'];S.render.resolution_x=650;S.render.resolution_y=1000;S.camera.data.ortho_scale=1.95;S.render.filepath=str(DEST/'oblique.png');bpy.ops.render.render(write_still=True,scene=S.name)
if 'REVIEW_ROOT' in globals():
 head=next(o for o in parts if '.Head' in o.name);coords=np.array([v.co[:] for v in head.data.vertices]);target=Vector((0,float(coords[:,1].mean()),float(coords[:,2].max()-.11)))
 for n,delta in [('HairOblique',(3,-5,2)),('HairTop',(0,-.001,5))]:
  cd=bpy.data.cameras.new('Survivor.Detail.'+n);cd.type='ORTHO';cd.ortho_scale=.43;cam=bpy.data.objects.new(cd.name,cd);S.collection.objects.link(cam);cam.location=target+Vector(delta);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();S.camera=cam
  S.render.resolution_x=724;S.render.resolution_y=724;S.render.filepath=str(DEST/(n.lower()+'.png'));bpy.ops.render.render(write_still=True,scene=S.name)
  if n=='HairOblique':detailcam=cam
 S.camera=detailcam
# Write a render-only review copy; the construction source remains recoverable.
bpy.data.libraries.write(str(OUT/(NAME.lower()+'-review.blend')),{S},fake_user=True,compress=True)
audit['rendered_from_reloaded_saved_file']=True;audit['review_images']=[str(DEST/(n.lower()+'-reference-vs-mesh.png')) for n in ['Front','Left','Back','Right']]
(OUT/'construction-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
print('REVIEW_SAVED',NAME,flush=True)
