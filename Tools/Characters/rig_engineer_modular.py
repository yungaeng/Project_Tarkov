"""Rig the existing engineer without changing the rest shape or wardrobe."""
import bpy, math, os, json
from mathutils import Vector
scene=bpy.context.scene
OUT=r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\FacilitiesEngineer\Modular'
root=bpy.data.objects['Engineer_Control']
deps=bpy.context.evaluated_depsgraph_get()
rest_samples={}
for ob in scene.objects:
    if ob.type=='MESH' and not any(c.name.startswith('90_') for c in ob.users_collection):
        ev=ob.evaluated_get(deps);me=ev.to_mesh();step=max(1,len(me.vertices)//25)
        rest_samples[ob.name]=[(i,ev.matrix_world@me.vertices[i].co) for i in range(0,len(me.vertices),step)];ev.to_mesh_clear()
rigcol=bpy.data.collections.new('00_RIG_FK');scene.collection.children[0].children.link(rigcol)
backup=bpy.data.collections.new('99_ORIGINAL_DRAWSTRING_CURVES');scene.collection.children[0].children.link(backup);backup.hide_render=True;backup.hide_viewport=True
ad=bpy.data.armatures.new('Engineer skeleton');rig=bpy.data.objects.new('Engineer_Rig',ad);rigcol.objects.link(rig);rig.parent=root;rig.show_in_front=True
rig['instructions']='Pose Mode: rotate FK bones. HoodString.L/R.01/.02 control the hoodie strings. Root moves the whole skeleton. Wardrobe switches remain on Engineer_Control.'
ad.display_type='OCTAHEDRAL'
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig;bpy.ops.object.mode_set(mode='EDIT')
spec={}
def bone(name,head,tail,parent=None,deform=True):
    b=ad.edit_bones.new(name);b.head=head;b.tail=tail;b.use_deform=deform
    if parent:b.parent=ad.edit_bones[parent]
    spec[name]=(Vector(head),Vector(tail),deform)
bone('Root',(0,0,0),(0,0,.18),deform=False)
bone('Hips',(0,.01,.97),(0,.01,1.10),'Root')
bone('Spine',(0,.01,1.10),(0,.01,1.28),'Hips')
bone('Chest',(0,.01,1.28),(0,.025,1.46),'Spine')
bone('Neck',(0,.025,1.46),(0,.015,1.565),'Chest')
bone('Head',(0,.015,1.565),(0,.015,1.86),'Neck')
for side,s in [('L',1),('R',-1)]:
    bone('Clavicle.'+side,(0,.025,1.46),(s*.16,.025,1.475),'Chest')
    bone('UpperArm.'+side,(s*.16,.025,1.475),(s*.35,.025,1.48),'Clavicle.'+side)
    bone('Forearm.'+side,(s*.35,.025,1.48),(s*.575,.027,1.48),'UpperArm.'+side)
    bone('Hand.'+side,(s*.575,.027,1.48),(s*.728,.027,1.48),'Forearm.'+side)
    bone('Thigh.'+side,(s*.08,.01,1.0),(s*.099,.013,.51),'Hips')
    bone('Shin.'+side,(s*.099,.013,.51),(s*.093,.03,.14),'Thigh.'+side)
    bone('Foot.'+side,(s*.093,.03,.14),(s*.093,-.075,.045),'Shin.'+side)
    bone('Toe.'+side,(s*.093,-.075,.045),(s*.093,-.15,.035),'Foot.'+side)
    bone('HoodString.'+side+'.01',(s*.042,-.075,1.54),(s*.049,-.12,1.45),'Chest')
    bone('HoodString.'+side+'.02',(s*.049,-.12,1.45),(s*.051,-.148,1.34),'HoodString.'+side+'.01')
bpy.ops.object.mode_set(mode='OBJECT')
main=ad.collections.new('BODY - FK');secondary=ad.collections.new('HOOD STRINGS - chains')
for b in ad.bones:
    (secondary if b.name.startswith('HoodString') else main).assign(b)
    b.color.palette='THEME04' if b.name.startswith('HoodString') else 'THEME03'
for p in rig.pose.bones:p.rotation_mode='XYZ'
# Drawstrings retain the same evaluated silhouette. Source curves stay in a hidden collection.
deps=bpy.context.evaluated_depsgraph_get()
for old in [o for o in list(scene.objects) if o.type=='CURVE' and any(c.name.startswith(('03_JACKET','04_CARGO')) for c in o.users_collection)]:
    me=bpy.data.meshes.new_from_object(old.evaluated_get(deps),depsgraph=deps)
    ob=bpy.data.objects.new(old.name+' - skinned',me)
    col=old.users_collection[0];col.objects.link(ob);ob.matrix_world=old.matrix_world.copy()
    old.hide_set(True)
    for c in list(old.users_collection):c.objects.unlink(old)
    backup.objects.link(old)
    for field in ['hide_viewport','hide_render']:
        dr=ob.driver_add(field).driver;dr.expression='not visible';var=dr.variables.new();var.name='visible';var.type='SINGLE_PROP';var.targets[0].id=root;var.targets[0].data_path='["'+('show_cargo_pants' if col.name.startswith('04_') else 'show_jacket_hoodie')+'"]'
def dist(p,a,b):
    d=b-a;t=max(0,min(1,(p-a).dot(d)/d.length_squared));return (p-(a+t*d)).length
def candidates(p,role):
    side='L' if p.x>=0 else 'R'
    if role=='head':return ['Head']
    if role=='hood':return ['HoodString.'+side+'.01','HoodString.'+side+'.02']
    if role=='hoodtip':return ['HoodString.'+side+'.02']
    if role=='belt':return ['Hips']
    if role=='boot':return ['Foot.'+side]
    if role=='arm' or (abs(p.x)>.175 and p.z>1.36):
        return ['Clavicle.'+side,'UpperArm.'+side,'Forearm.'+side,'Hand.'+side]
    if p.z>1.57:return ['Head']
    if p.z>1.48:return ['Neck','Head','Chest']
    if p.z<1.04:
        if p.z<.10:return ['Foot.'+side,'Toe.'+side]
        return ['Hips','Thigh.'+side,'Shin.'+side,'Foot.'+side]
    return ['Hips','Spine','Chest','Neck']
def role(o,c):
    n=o.name
    if c.name.startswith(('01_BODY','07_GLASSES')):
        return 'body' if o.type=='MESH' and len(o.data.vertices)==71278 else 'head'
    if c.name.startswith('02_BASE'):return 'body'
    if n.startswith('Hood drawstring'):return 'hood'
    if n.startswith('Drawstring tip'):return 'hoodtip'
    if c.name.startswith('06_BELT'):return 'belt'
    if c.name.startswith('05_BOOTS'):return 'boot'
    if n.startswith(('Jacket sleeve','Rolled grey cuff','Shoulder safety')):return 'arm'
    return 'body'
bound=[];rigid_curves=[];weight_errors=[]
for c in list(scene.collection.children_recursive):
    if not c.name.startswith(('01_BODY','02_BASE','03_JACKET','04_CARGO','05_BOOTS','06_BELT','07_GLASSES')):continue
    for ob in list(c.objects):
        if ob==root or ob.type not in ['MESH','CURVE']:continue
        ro=role(ob,c)
        if ob.type=='CURVE':
            # Facial curves and jacket seam curves follow a bone without changing their data.
            target='Head' if ro=='head' else 'Chest'
            if c.name.startswith('04_CARGO'):target='Shin.L' if '1' in ob.name and '-1' not in ob.name else 'Shin.R'
            if c.name.startswith('05_BOOTS'):target='Foot.R' if '-1' in ob.name else 'Foot.L'
            if c.name.startswith('06_BELT'):target='Hips'
            world=ob.matrix_world.copy();ob.parent=rig;ob.parent_type='BONE';ob.parent_bone=target
            bpy.context.view_layer.update();ob.matrix_world=world;rigid_curves.append(ob.name);continue
        # Preserve inherited groups used by fitting modifiers; add separate deform groups.
        groups={name:ob.vertex_groups.new(name=name) for name,(a,b,d) in spec.items() if d}
        missing=0
        for vt in ob.data.vertices:
            p=ob.matrix_world@vt.co;names=candidates(p,ro)
            if len(names)==1:weights=[(names[0],1.)]
            else:
                distances=sorted((dist(p,spec[n][0],spec[n][1]),n) for n in names)[:3]
                values=[(n,1/(d+.018)**4) for d,n in distances];total=sum(w for n,w in values);weights=[(n,w/total) for n,w in values]
            for name,w in weights:groups[name].add([vt.index],w,'REPLACE')
            if abs(sum(w for n,w in weights)-1)>1e-5:missing+=1
        mo=ob.modifiers.new('Engineer skin binding','ARMATURE');mo.object=rig;mo.use_deform_preserve_volume=True
        # Armature before smoothing and thickness, while retaining the same rest surface.
        idx=ob.modifiers.find(mo.name);ob.modifiers.move(idx,0)
        bound.append(ob.name)
        if missing:weight_errors.append((ob.name,missing))
rig['bound_mesh_count']=len(bound)
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get();rest_error=0
for name,samples in rest_samples.items():
    ob=bpy.data.objects.get(name)
    if not ob:continue
    ev=ob.evaluated_get(deps);me=ev.to_mesh()
    for i,p in samples:
        if i<len(me.vertices):rest_error=max(rest_error,(ev.matrix_world@me.vertices[i].co-p).length)
    ev.to_mesh_clear()
scene['rig_version']='FK humanoid + bilateral 2-bone hoodie string chains; existing shapes and wardrobe retained.'
report={'bones':len(ad.bones),'deform_bones':sum(b.use_deform for b in ad.bones),'bound_meshes':len(bound),'bone_parented_curves':len(rigid_curves),'weight_errors':weight_errors,'rest_shape_max_sample_error_m':rest_error,'rig':'Engineer_Rig','pose':'Rest T-pose','original_shapes_preserved':rest_error<.00001,'extra_chains':['HoodString.L.01 > HoodString.L.02','HoodString.R.01 > HoodString.R.02']}
open(os.path.join(OUT,'rig-validation.json'),'w',encoding='utf-8').write(json.dumps(report,ensure_ascii=False,indent=2))
instructions='''기존 의상 유지 / FK 리깅

engineer-modular-rigged-v1.blend를 엽니다.
Engineer_Rig 선택 > Pose Mode에서 본을 회전합니다.
Root: 전체 이동 / Hips, Spine, Chest, Neck, Head: 몸통과 머리
UpperArm, Forearm, Hand.L/R: 팔과 손
Thigh, Shin, Foot, Toe.L/R: 다리와 발
HoodString.L/R.01 > .02: 후드 끈의 2단 보조 본 체인

Engineer_Control의 show_* 체크로 기존 의상을 개별 탈착할 수 있습니다.
리깅 전 모델의 체형, 머리, 의상은 유지했습니다.
FK 리그입니다. IK, 손가락 개별 리깅, 자동 물리, 애니메이션 클립은 포함하지 않습니다.
99_ORIGINAL_DRAWSTRING_CURVES는 보존용 원본 커브입니다.
'''
open(os.path.join(OUT,'리깅_사용방법.txt'),'w',encoding='utf-8').write(instructions)
readme=bpy.data.texts.new('README - RIG');readme.write(instructions)
bpy.context.view_layer.update()
filepath=os.path.join(OUT,'engineer-modular-rigged-v1.blend')
bpy.data.libraries.write(filepath,{scene,readme,bpy.data.texts['README - WARDROBE']},fake_user=True)
print('SAVED',filepath,json.dumps(report,ensure_ascii=False))
