"""Reload staged native/runtime copies and inspect four licensed motion samples.

Checks all skinned parts, then renders clothing variants from four directions.
Uses the established production bind-position correction. Does not run the game.
"""
import bpy,json,textwrap,math,sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:/Git Repository/Project_Tarkov');NAME=CHARACTER
OUT=ROOT/'Assets/ArtSource/Characters/RemainingCharactersFinal20261211'/NAME
manifest=json.loads((OUT/'runtime-manifest.json').read_text(encoding='utf-8'));ROLE=manifest['role']
with bpy.data.libraries.load(str(OUT/(NAME.lower()+'-rigged.blend')),link=False) as (src,dst):dst.scenes=src.scenes
S=dst.scenes[0];rig=next(o for o in S.objects if o.type=='ARMATURE' and o.get('role')==ROLE)
body=next(o for o in rig.children if '.Body' in o.name)
original=(ROOT/'Tools/Characters/preview_projected_medic_rig.py').read_text(encoding='utf-8')
code=original.replace("ROOT/'Assets/Models/Player/CombatMedic/character.mesh'","OUT/'Runtime/character.mesh'")
code=code.replace("bpy.data.objects['CombatMedic.Rig']","rig_ref").replace("bpy.data.objects['CombatMedic.Body']","body_ref")
code=code.replace('for o in bpy.data.objects:','for o in bpy.context.scene.objects:')
code=code.replace("cam=bpy.data.objects.get('CombatMedic.RigReview.Camera')","cam=None")
code=code.replace("s.render.engine='CYCLES'","s.render.engine='BLENDER_WORKBENCH'")
code=code.replace('slot.material=m',"m.diffuse_color=node.inputs['Base Color'].default_value;slot.material=m")
code=code.replace("bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-rigged.blend'))","bpy.data.libraries.write(str(OUT/(NAME.lower()+'-rigged.blend')),{bpy.context.scene},fake_user=True,compress=True)")
# Verify native armature deformation for every exported skin / garment, not just
# the body. Meshes and influence order are read from the saved file.
needle='        ev.to_mesh_clear();assert max(errors)<.0001,(clip,max(errors))'
extra="""        ev.to_mesh_clear();assert max(errors)<.0001,(clip,max(errors))
        part_errors={}
        for obj in rig.children:
            if obj.type!='MESH':continue
            evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=evaluated.to_mesh();maximum=0.
            for vi,v in enumerate(obj.data.vertices):
                expected=Vector()
                for w in v.groups:
                    if w.weight>0:expected+=native(palette[names.index(obj.vertex_groups[w.group].name)]@Vector((v.co.x*100,v.co.z*100,-v.co.y*100)))*w.weight
                maximum=max(maximum,(mesh.vertices[vi].co-expected).length)
            evaluated.to_mesh_clear();assert maximum<.0001,(clip,obj.name,maximum)
            part_errors[obj.name]=maximum*1000
"""
code=code.replace(needle,extra)
code=code.replace("native_runtime_max_error_mm=max(errors)*1000)","native_runtime_max_error_mm=max(errors)*1000,all_parts_max_error_mm=part_errors)")
code=code.replace("'CombatMedic.","'"+ROLE+'.')
if NAME=='Merchant':
 # Merchant is an unarmed civilian: review only walking and farming/search.
 start=code.index("        ns={'__file__':",code.index('    for frame,clip,time in '))
 end=code.index('        s.frame_set(frame)',start)
 code=code[:start]+"        animated=merchant_motion(clip,time)\n"+code[end:]
 code=code.replace("    for frame,clip,time in [(1,'idle',.15),(16,'walk forward',.30),(31,'run forward',.22),(46,'idle crouching',.15)]:", "    merchant_motion=merchant_motion_sampler(ROOT,nodes,locals,bind)\n    for frame,clip,time in [(1,'unarmed walk',.15),(16,'unarmed walk',.45),(31,'unarmed walk',.75),(61,'farming',0),(76,'farming',.6),(91,'farming',1.2),(106,'farming',1.8),(121,'farming',2.4)]:")
 code=code.replace("'pose-'+clip.replace(' ','-')+'.png'", "'pose-'+clip.replace(' ','-')+'-'+str(frame)+'.png'")
 code=code.replace('s.frame_end=46','s.frame_end=121')
namespace={'__file__':str(ROOT/'Tools/Characters/preview_projected_medic_rig.py'),'__name__':'remaining_review','rig_ref':rig,'body_ref':body,'NAME':NAME,'names':[g.name for g in body.vertex_groups]}
if NAME=='Merchant':
 sys.path.insert(0,str(ROOT/'Tools/Characters'))
 import importlib,merchant_motion_samples,review_special_farming
 importlib.reload(review_special_farming);importlib.reload(merchant_motion_samples)
 namespace['merchant_motion_sampler']=merchant_motion_samples.merchant_motion_sampler
exec(compile(code,'remaining_pose_review','exec'),namespace);namespace['OUT']=OUT
previous=bpy.context.window.scene
try:
 bpy.context.window.scene=S
 if NAME=='Merchant':S.timeline_markers.clear()
 rig.select_set(True)
 if S.world is None:S.world=bpy.data.worlds.new(ROLE+'.ReviewWorld')
 namespace['run']()
 manifest=json.loads((OUT/'runtime-manifest.json').read_text(encoding='utf-8'));manifest['pose_check_pending']=False
 DEST=OUT/'WardrobeReview';DEST.mkdir(exist_ok=True);S.frame_set(1)
 S.render.engine='BLENDER_WORKBENCH';S.render.resolution_x=600;S.render.resolution_y=800;S.render.resolution_percentage=100
 S.display.shading.color_type='MATERIAL';S.display.shading.show_cavity=True;S.render.film_transparent=True
 cam=S.camera;cam.data.type='ORTHO';cam.data.ortho_scale=2.02
 outfits={'clothed':{1,2,8},'underwear':{3,4} if NAME=='Engineer' else {4}}
 if NAME!='Merchant':outfits['armored']={1,2,6,7,8}
 captures=[]
 for outfit,tags in outfits.items():
  for o in rig.children:
   if o.type=='MESH':o.hide_render=o.get('garment',0) not in ({0}|tags);o.hide_set(o.hide_render)
  for view,delta in [('front',(0,-5,0)),('left',(5,0,0)),('back',(0,5,0)),('right',(-5,0,0))]:
   target=Vector((0,0,.90));cam.location=target+Vector(delta);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();S.render.filepath=str(DEST/(outfit+'-'+view+'.png'));bpy.ops.render.render(write_still=True);captures.append(S.render.filepath)
 for o in rig.children:
  if o.type=='MESH':o.hide_render=o.get('garment',0) not in {0,1,2,8};o.hide_set(o.hide_render)
 cam.location=(2,-5,2.1);cam.rotation_euler=(Vector((0,0,.9))-cam.location).to_track_quat('-Z','Y').to_euler();S.camera=cam
 S.render.filepath=str(OUT/'runtime-clothed-preview.png');bpy.ops.render.render(write_still=True)
 manifest['wardrobe_review_captures']=captures;manifest['native_pose_animation_frames']=[1,16,31,46]
 if NAME=='Merchant':
  manifest['native_pose_animation_frames']=[1,16,31,61,76,91,106,121]
  manifest['motion_review_scope']=['unarmed_walk','farming']
  manifest['motion_review_sources']=['Assets/Animations/Characters/Imported/Quaternius/UAL1_Standard.glb#Walk_Loop','Assets/Animations/Characters/CorpseLoot.anim','Assets/Animations/Characters/CorpseSearch.anim']
  manifest['motion_review_limitations']='Offline authored poses only; world corpse placement/contact IK and continuous game execution not performed.'
 manifest['pending']='Final visual acceptance of saved poses and wardrobe, then runtime installation.'
 (OUT/'runtime-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
 bpy.data.libraries.write(str(OUT/(NAME.lower()+'-rigged.blend')),{S},fake_user=True,compress=True)
 print('SAVED_POSE_AND_WARDROBE_REVIEW',NAME,len(captures),flush=True)
finally:bpy.context.window.scene=previous
