"""Render actual saved head red / hair black against registered source masks."""
import bpy,numpy as np,json
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:/Git Repository/Project_Tarkov');NAME=CHARACTER
OUT=ROOT/'Assets/ArtSource/Characters/RemainingCharactersFinal20261211'/NAME
audit=json.loads((OUT/'construction-audit.json').read_text(encoding='utf-8'));C=audit['retarget_config']
with bpy.data.libraries.load(str(OUT/(NAME.lower()+'-fourview-work.blend')),link=False) as (src,dst):dst.scenes=src.scenes
S=dst.scenes[0];col=next(c for c in S.collection.children if 'Separate body' in c.name)
head=next(o for o in col.objects if '.Head' in o.name);hair=next(o for o in col.objects if '.Hair' in o.name)
for o in S.objects:
 if o.type=='MESH':o.hide_render=o not in (head,hair)
head.color=(1,0,0,1);hair.color=(.01,.01,.01,1)
S.render.engine='BLENDER_WORKBENCH';S.display.shading.light='FLAT';S.display.shading.color_type='OBJECT';S.display.shading.show_cavity=False;S.display.shading.show_shadows=False;S.render.film_transparent=True;S.render.resolution_percentage=100;S.view_settings.view_transform='Standard'
im=bpy.data.images.load(str(ROOT/'docs/img/새 폴더'/C['hair']),check_existing=False);w,h=im.size;P=np.array(im.pixels[:],dtype=np.float32).reshape(h,w,4)[::-1];scale=C['hscale'];anchor=C['anchor'];report={}
for n,x0,x1,cx in C['hviews']:
 u=((x0+x1)/2-cx)/scale;z=(anchor-h/2)/scale;target=Vector((u if n=='Front' else -u,0,z)) if n in ('Front','Back') else Vector((0,u if n=='Left' else -u,z))
 d={'Front':(0,-4,0),'Back':(0,4,0),'Left':(4,0,0),'Right':(-4,0,0)}[n]
 cd=bpy.data.cameras.new(NAME+'.Coverage.'+n);cd.type='ORTHO';cam=bpy.data.objects.new(cd.name,cd);S.collection.objects.link(cam);cam.location=target+Vector(d);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();S.camera=cam
 S.render.resolution_x=x1-x0;S.render.resolution_y=h;cd.ortho_scale=h/scale;fr=cd.view_frame(scene=S);cd.ortho_scale*=(h/scale)/(max(v.y for v in fr)-min(v.y for v in fr))
 path=OUT/'Review'/('hair-coverage-'+n.lower()+'.png');S.render.filepath=str(path);bpy.ops.render.render(write_still=True,scene=S.name)
 im=bpy.data.images.load(str(path),check_existing=False);a=np.array(im.pixels[:],dtype=np.float32).reshape(h,x1-x0,4)[::-1]
 skin=(a[:,:,0]>.8)&(a[:,:,1]<.15)&(a[:,:,3]>.5);mask=P[:,x0:x1,3]>.5
 padded=np.pad(mask,2);inside=np.logical_and.reduce([padded[y:y+h,x:x+x1-x0] for y in range(5) for x in range(5)])
 exposed=skin&inside;yy,xx=np.where(exposed);report[n]={'skin_pixels_in_original_hair_mask':int(exposed.sum()),'bbox_source_pixels':[int(xx.min()+x0),int(yy.min()),int(xx.max()+x0),int(yy.max())] if len(xx) else None}
 print('VISIBLE_SKULL_COVERAGE',NAME,n,report[n],flush=True)
(OUT/'visible-head-coverage.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
