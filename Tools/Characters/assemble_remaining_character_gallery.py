"""Package all three finished authoring scenes, rigs and a neutral-pose gallery."""
import bpy,math,json,hashlib
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:/Git Repository/Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/RemainingCharactersFinal20261211'
G=bpy.data.scenes.new('Remaining Characters | Gallery');G.render.engine='BLENDER_WORKBENCH';G.render.resolution_x=1600;G.render.resolution_y=1000;G.render.resolution_percentage=100;G.render.image_settings.file_format='PNG';G.render.film_transparent=False;G.view_settings.view_transform='Standard'
G.display.shading.light='STUDIO';G.display.shading.color_type='MATERIAL';G.display.shading.show_cavity=True;G.display.shading.show_shadows=True
G.display.shading.background_type='WORLD';G.display.shading.background_color=(.035,.035,.035)
G.world=bpy.data.worlds.new('Remaining Characters Gallery World');G.world.color=(.035,.035,.035)
scenes={G};summary=[];packed_originals=set()
for name,offset in [('Engineer',-.95),('Merchant',0.),('Survivor',.95)]:
 folder=OUT/name;m=json.loads((folder/'runtime-manifest.json').read_text(encoding='utf-8'));assert m['runtime_installed']
 config=json.loads((folder/'construction-audit.json').read_text(encoding='utf-8'))['retarget_config']
 for filename in {config['body'],config['hair'],config['full']}:
  path=ROOT/'docs/img/새 폴더'/filename;image=bpy.data.images.load(str(path),check_existing=False);image.pack();image.use_fake_user=True;image['original_sha256']=hashlib.sha256(path.read_bytes()).hexdigest();packed_originals.add(image)
 with bpy.data.libraries.load(str(folder/(name.lower()+'-fourview-work.blend')),link=False) as (src,dst):dst.scenes=src.scenes
 s=dst.scenes[0];s.name=name+' | Authoring and immutable four-view frames';scenes.add(s)
 col=next(c for c in s.collection.children if 'Separate body' in c.name)
 root=bpy.data.objects.new(name+' | Gallery placement',None);G.collection.objects.link(root);root.location.x=offset
 for ob in col.objects:
  if ob.type!='MESH':continue
  cp=ob.copy();G.collection.objects.link(cp);cp.parent=root;cp.location=ob.location.copy();cp.hide_render=False;cp.show_wire=False
 with bpy.data.libraries.load(str(folder/(name.lower()+'-rigged.blend')),link=False) as (src,dst):dst.scenes=src.scenes
 rs=dst.scenes[0];rs.name=name+(' | Rig wardrobe walk and farming' if name=='Merchant' else ' | Rig wardrobe and four motion samples');scenes.add(rs)
 font=bpy.data.curves.new(name+' label','FONT');font.body=name;font.align_x='CENTER';font.size=.10
 label=bpy.data.objects.new(name+' label',font);G.collection.objects.link(label);label.location=(offset,-.10,-.12);label.rotation_euler=(math.pi/2,0,0)
 mat=bpy.data.materials.new(name+' label material');mat.diffuse_color=(.8,.83,.88,1);font.materials.append(mat)
 summary.append({'name':name,'role':m['role'],'source_vertices':m['final_character_source_vertices'],'runtime_triangles':m['triangles'],'joints':m['joints'],'authoring_scene':s.name,'rig_scene':rs.name})
cam=bpy.data.objects.new('Remaining Characters Gallery Camera',bpy.data.cameras.new('Remaining Characters Gallery Camera'));G.collection.objects.link(cam);cam.location=(0,-7,2.4);cam.rotation_euler=(Vector((0,0,.83))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=3.25;G.camera=cam
G['characters']=json.dumps(summary,ensure_ascii=False);G['runtime_installation_report']=str(OUT/'installation-report.json')
G.render.filepath=str(OUT/'remaining-characters-preview.png');bpy.ops.render.render(write_still=True,scene=G.name)
bpy.data.libraries.write(str(OUT/'remaining-characters.blend'),scenes|packed_originals,fake_user=True,compress=True)
(OUT/'gallery-manifest.json').write_text(json.dumps({'characters':summary,'file':'remaining-characters.blend','preview':'remaining-characters-preview.png'},ensure_ascii=False,indent=2),encoding='utf-8')
print('SAVED_COMPLETE_GALLERY',len(scenes),json.dumps(summary),flush=True)
