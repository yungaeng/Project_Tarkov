import bpy, os, json, math
from mathutils import Vector, Quaternion
OUT=r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\FacilitiesEngineer\Modular'
scene=bpy.context.scene;rig=bpy.data.objects['Engineer_Rig'];root=bpy.data.objects['Engineer_Control']
# Keep the original evaluated fit of the base layer, then bind that rest surface.
# This removes legacy Shrinkwrap dependencies on the other scene's stationary body.
with bpy.data.libraries.load(os.path.join(OUT,'engineer-modular-v1.blend'),link=False) as (src,dst):
    names=tuple(src.objects);dst.objects=list(names)
loaded=dict(zip(names,dst.objects));temp=bpy.data.scenes.new('Rig validation baseline')
for o in loaded.values():temp.collection.objects.link(o)
bpy.context.window.scene=temp;bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
reference={};fitted={}
for name,ob in loaded.items():
    if ob.type not in ['MESH','CURVE']:continue
    ev=ob.evaluated_get(dg);me=ev.to_mesh();step=max(1,len(me.vertices)//40)
    reference[name]=[(i,(ev.matrix_world@v.co).copy()) for i,v in enumerate(me.vertices) if i%step==0]
    if any(m.type=='SHRINKWRAP' for m in ob.modifiers):fitted[name]=bpy.data.meshes.new_from_object(ev,depsgraph=dg)
    ev.to_mesh_clear()
bpy.context.window.scene=scene
def segment(p,a,b):
    q=b-a;t=max(0,min(1,(p-a).dot(q)/q.length_squared));return (p-a-q*t).length
for name,me in fitted.items():
    ob=scene.objects.get(name)
    if not ob:continue
    ob.data=me
    for m in list(ob.modifiers):
        if m.type!='ARMATURE':ob.modifiers.remove(m)
    ob.vertex_groups.clear();groups={b.name:ob.vertex_groups.new(name=b.name) for b in rig.data.bones if b.use_deform}
    for v in me.vertices:
        p=ob.matrix_world@v.co;side='L' if p.x>=0 else 'R';names=['Hips','Spine','Chest','Neck'] if p.z>1.04 else ['Hips','Thigh.'+side,'Shin.'+side]
        ds=sorted((segment(p,rig.data.bones[n].head_local,rig.data.bones[n].tail_local),n) for n in names)[:3]
        ws=[(n,1/(d+.018)**4) for d,n in ds];total=sum(w for n,w in ws)
        for n,w in ws:groups[n].add([v.index],w/total,'REPLACE')
for ob in loaded.values():bpy.data.objects.remove(ob,do_unlink=True)
bpy.data.scenes.remove(temp)
bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();rest_errors=[]
for name,samples in reference.items():
    ob=scene.objects.get(name)
    if not ob or ob.type not in ['MESH','CURVE']:continue
    ev=ob.evaluated_get(dg);me=ev.to_mesh()
    if all(i<len(me.vertices) for i,p in samples):
        error=max(((ev.matrix_world@me.vertices[i].co-p).length for i,p in samples),default=0);rest_errors.append((error,name))
    ev.to_mesh_clear()
def points(name):
    ob=scene.objects[name];ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());me=ev.to_mesh();pts=[(ev.matrix_world@v.co).copy() for v in me.vertices];ev.to_mesh_clear();return pts
checks=['Boot sole 1','Drawstring tip 1','Chest pocket 1','Rolled grey cuff 1']
baseline={n:points(n) for n in checks}
def rotate(name,axis,angle):
    pb=rig.pose.bones[name];pb.rotation_mode='QUATERNION';local=pb.bone.matrix_local.to_3x3().inverted()@Vector(axis);pb.rotation_quaternion=Quaternion(local,angle)
rotate('UpperArm.L',(0,1,0),.5);rotate('UpperArm.R',(0,1,0),-.5)
rotate('Forearm.L',(0,0,1),-.25);rotate('Shin.L',(1,0,0),.5)
rotate('Head',(0,0,1),.12);rotate('HoodString.L.01',(1,0,0),.3);rotate('HoodString.L.02',(1,0,0),.4)
bpy.context.view_layer.update()
movement={n:max((a-b).length for a,b in zip(points(n),baseline[n])) for n in checks}
scene.render.filepath=os.path.join(OUT,'engineer-rig-pose-test.png');bpy.ops.render.render(scene=scene.name,write_still=True)
# Check wardrobe switches while the rig is posed, then return to rest.
toggles={}
for prop,prefix in [('show_jacket_hoodie','03_JACKET'),('show_cargo_pants','04_CARGO'),('show_boots','05_BOOTS'),('show_belt_tools','06_BELT'),('show_glasses','07_GLASSES')]:
    root[prop]=False;root.update_tag();bpy.context.view_layer.update()
    objects=[o for c in scene.collection.children_recursive if c.name.startswith(prefix) for o in c.objects]
    toggles[prop]=bool(objects) and all(o.hide_viewport and o.hide_render for o in objects)
    root[prop]=True;root.update_tag();bpy.context.view_layer.update()
for pb in rig.pose.bones:pb.matrix_basis.identity()
bpy.context.view_layer.update()
missing=[];invalid=[]
for ob in scene.objects:
    if ob.type!='MESH' or not any(m.type=='ARMATURE' and m.object==rig for m in ob.modifiers):continue
    deform={g.index for g in ob.vertex_groups if g.name in rig.data.bones and rig.data.bones[g.name].use_deform}
    for v in ob.data.vertices:
        total=sum(g.weight for g in v.groups if g.group in deform)
        if total<.999 or total>1.001:missing.append((ob.name,v.index,total))
    for m in ob.modifiers:
        if m.type=='ARMATURE' and m.object!=rig:invalid.append(ob.name)
max_rest=max(e for e,n in rest_errors)
report={'bones':len(rig.data.bones),'deform_bones':sum(b.use_deform for b in rig.data.bones),'bound_meshes':rig['bound_mesh_count'],'original_shapes_preserved':max_rest<.00001,'rest_shape_max_sample_error_m':max_rest,'rest_shape_top_errors':sorted(rest_errors,reverse=True)[:5],'normalized_weights':not missing,'weight_failures':missing[:10],'pose_test_movement_m':movement,'hood_chain_deforms':movement['Drawstring tip 1']>.005,'wardrobe_toggles':toggles,'default_pose':'rest T-pose','rig_type':'FK','no_legacy_shrinkwrap_targets':not any(m.type=='SHRINKWRAP' for o in scene.objects for m in o.modifiers)}
open(os.path.join(OUT,'rig-validation.json'),'w',encoding='utf-8').write(json.dumps(report,ensure_ascii=False,indent=2))
scene['rig_validation_pass']=report['original_shapes_preserved'] and report['normalized_weights'] and report['hood_chain_deforms'] and all(toggles.values())
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
scene.render.filepath=os.path.join(OUT,'engineer-rig-rest.png');bpy.ops.render.render(scene=scene.name,write_still=True)
bpy.data.libraries.write(os.path.join(OUT,'engineer-modular-rigged-v1.blend'),{scene,bpy.data.texts['README - RIG'],bpy.data.texts['README - WARDROBE']},fake_user=True)
print(json.dumps(report,ensure_ascii=False))
