"""Restore the original packed PNG and place four exact, unwarped UV crops.

The reference PNG bytes are copied from Blender's packed file, not re-rendered.
Old traced guides and the rejected projection deformation are kept in an archive.
"""
import bpy, hashlib, json
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:\Git Repository\Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/02_Trainer_Bald'
REF=OUT/'OriginalReference';REF.mkdir(parents=True,exist_ok=True)
source=ROOT/'docs/img/새 폴더/02_trainer_bald_v2.png'
raw=source.read_bytes();png=REF/'02_trainer_bald_v2.original.png'
png.write_bytes(raw)
original_hash=hashlib.sha256(raw).hexdigest()
im=bpy.data.images.load(str(png),check_existing=True);im.use_fake_user=True;im.pack()

def coll(name):
 c=bpy.data.collections.get(name)
 if not c:c=bpy.data.collections.new(name);bpy.context.scene.collection.children.link(c)
 return c
archive=coll('ARCHIVE_Rejected_Fit_And_Previous_Guides')
base=bpy.data.objects['Trainer_Bald.ConnectedMesh']
rejected=base.copy();rejected.data=base.data.copy();rejected.name='Rejected_Automatic_Projection_Fit';archive.objects.link(rejected)
if Path(bpy.data.filepath).name!='trainer-bald-04-central-fourview-check.blend':
 with bpy.data.libraries.load(str(OUT/'trainer-bald-04-central-fourview-check.blend'),link=False) as (src,dst):
  dst.objects=['Trainer_Bald.ConnectedMesh']
 restored=dst.objects[0];base.data=restored.data.copy();bpy.data.objects.remove(restored,do_unlink=True)
base.location=(0,0,0);base['status']='Restored anatomy before rejected silhouette warp. Anatomical correction pending.'
for n in ['Front','Left','Back','Right']:
 ob=bpy.data.objects.get(n+'.FlatTrace')
 if ob:
  ob.name=n+'.PreviousTrace.Archived'
  for c in list(ob.users_collection):c.objects.unlink(ob)
  archive.objects.link(ob)
archive.hide_viewport=True;archive.hide_render=True
images=coll('00_ORIGINAL_IMAGE_Four_Unwarped_Views')

def image_material(name,opacity=1):
 mat=bpy.data.materials.new(name);mat.use_nodes=True
 nt=mat.node_tree;nt.nodes.clear()
 tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im;tex.interpolation='Linear'
 emission=nt.nodes.new('ShaderNodeEmission');nt.links.new(tex.outputs['Color'],emission.inputs['Color'])
 transparent=nt.nodes.new('ShaderNodeBsdfTransparent');mix=nt.nodes.new('ShaderNodeMixShader')
 mix.inputs[0].default_value=opacity;nt.links.new(transparent.outputs[0],mix.inputs[1]);nt.links.new(emission.outputs[0],mix.inputs[2])
 out=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(mix.outputs[0],out.inputs['Surface'])
 mat.diffuse_color=(1,1,1,opacity)
 return mat

for name,x0,x1,cx,loc in [
 ('Front',10,500,260,(0,-.61,0)),('Left',505,680,590,(-.66,0,0)),
 ('Back',725,1210,967,(0,.61,0)),('Right',1310,1490,1390,(.66,0,0))]:
 y0,y1=80,992
 pixel=[(x0,y1),(x1,y1),(x1,y0),(x0,y0)]
 vs=[]
 for x,y in pixel:
  u=(x-cx)/500;z=(984-y)/500
  vs.append({'Front':(u,0,z),'Back':(-u,0,z),'Left':(0,u,z),'Right':(0,-u,z)}[name])
 me=bpy.data.meshes.new(name+'.OriginalCropUV');me.from_pydata(vs,[],[(0,1,2,3)]);me.update()
 uv=me.uv_layers.new(name='ExactOriginalPixels')
 for loop,(x,y) in zip(me.loops,pixel):uv.data[loop.index].uv=(x/1536,1-y/1024)
 ob=bpy.data.objects.new(name+'.OriginalImage',me);images.objects.link(ob);ob.location=loc
 me.materials.append(image_material(name+'.OriginalPNG.Overlay',.34))
 ob.hide_select=True;ob.lock_location=(True,True,True);ob.lock_rotation=(True,True,True);ob.lock_scale=(True,True,True)
 ob['source_sha256']=original_hash;ob['source_image']=str(png);ob['uv_crop_source_pixels']=[x0,y0,x1,y1]
 ob['no_warp']='Exact original PNG UV crop, same 500px/metre, no image transformation.'
 ob.hide_render=True

# Also retain the complete uncropped source as an image empty for direct inspection.
full=bpy.data.objects.new('ORIGINAL_FULL_SHEET',None);images.objects.link(full)
full.empty_display_type='IMAGE';full.data=im;full.empty_display_size=3.072
full.location=(2.35,.7,1.008);full.rotation_euler=(1.57079632679,0,0)
full.hide_set(True);full.hide_render=True
full['instruction']='Unhide to inspect the complete original attached sheet; the PNG is packed.'
for ob in bpy.context.scene.objects:ob.select_set(False)
base.select_set(True);bpy.context.view_layer.objects.active=base
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  sp=area.spaces.active;sp.region_3d.view_location=(0,0,.89)
  sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y')
  sp.region_3d.view_distance=3.;sp.region_3d.view_perspective='ORTHO'
  sp.shading.type='MATERIAL'
(REF/'original-image-provenance.json').write_text(json.dumps({'source':str(source),'sha256':original_hash,'bytes':len(raw),'width':1536,'height':1024,'reencoded':False},indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-bald-06-original-reference-reset.blend'))
print('RESTORED_ORIGINAL',str(png),original_hash,len(raw))
