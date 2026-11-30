import bpy, os, math, json
from mathutils import Vector
scene=bpy.context.scene
OUT=r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\FacilitiesEngineer\Modular'
root=bpy.data.objects['Engineer_Control']
for o in scene.objects:
    if o.name.startswith('Boot sole') or o.name.startswith('Tread'):
        for v in o.data.vertices:v.co.y=-.028+(v.co.y+.008)*1.32
    if o.name.startswith('Boot rounded toe'):
        for v in o.data.vertices:
            v.co.y=-.071+(v.co.y+.05)*1.4
            v.co.z=.065+(v.co.z-.076)*1.38
# Proportion pass, applied to copied head geometry only; the source remains unchanged.
headcols=[c for c in scene.collection.children_recursive if c.name.startswith(('01_BODY_FACE_HAIR','07_GLASSES'))]
body=next(o for o in scene.objects if o.type=='MESH' and len(o.data.vertices)==71278)
pivot=Vector((0,.015,1.52));factor=1.22
for c in headcols:
    for o in c.objects:
        if o==root or o==body or o.type=='EMPTY':continue
        inv=o.matrix_world.inverted()
        if o.type=='MESH':
            for v in o.data.vertices:v.co=inv@(pivot+(o.matrix_world@v.co-pivot)*factor)
        elif o.type=='CURVE':
            for sp in o.data.splines:
                for p in sp.bezier_points:
                    p.co=inv@(pivot+(o.matrix_world@p.co-pivot)*factor)
                    p.handle_left=inv@(pivot+(o.matrix_world@p.handle_left-pivot)*factor)
                    p.handle_right=inv@(pivot+(o.matrix_world@p.handle_right-pivot)*factor)
        # Only use independent material copies when tuning copied source parts.
        if o.type=='MESH' and any(t in o.name for t in ['헤어','머리','두피']):
            for slot in o.material_slots:
                if slot.material:
                    slot.material=slot.material.copy()
                    for n in slot.material.node_tree.nodes if slot.material.use_nodes else []:
                        if n.type=='BSDF_PRINCIPLED':n.inputs['Roughness'].default_value=.83
            if '내부 두피' in o.name:
                m=bpy.data.materials.new('Inner scalp hair brown');m.use_nodes=True
                bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Base Color'].default_value=(.045,.025,.015,1);bs.inputs['Roughness'].default_value=.9
                o.data.materials.clear();o.data.materials.append(m)
for name,color in [('Workwear - charcoal blue',(.034,.045,.067,1)),('Workwear seams',(.11,.13,.16,1)),('Hoodie warm grey',(.27,.25,.23,1))]:
    m=bpy.data.materials[name];m.diffuse_color=color
    next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'].default_value=color
cam=scene.camera
cam.data.ortho_scale=2.13
def aim(loc,center=(0,0,.96)):
    cam.location=loc;cam.rotation_euler=(Vector(center)-cam.location).to_track_quat('-Z','Y').to_euler()
aim((0,-5,.96))
# Store human-readable instructions beside the editable file.
instructions='''설비 엔지니어 / 편집 가능한 모듈형 의상

engineer-modular-v1.blend를 Blender에서 열어 편집합니다.
Engineer_Control 선택 > Object Properties > Custom Properties:
show_jacket_hoodie: 작업복 상의와 후드
show_cargo_pants: 카고 바지
show_boots: 부츠
show_belt_tools: 벨트, 공구, 장갑
show_glasses: 안경
각 체크를 끄면 해당 부품만 숨겨집니다. 렌더에도 반영됩니다.
Outliner의 번호별 컬렉션으로도 분리되어 있습니다.
몸체와 기본 속옷은 의상 아래에 보존되어 있습니다.
의상은 별도 메시와 수정 가능한 Subdivision / Solidify 모디파이어로 구성했습니다.

기존 프로젝트의 설비 엔지니어 메시를 복제해 작업했습니다.
원본 5인 캐릭터 파일은 덮어쓰지 않았습니다.
리깅, 애니메이션, 물리 시뮬레이션은 포함하지 않습니다.
이미지 생성 결과와 완전히 동일한 자동 복원 모델은 아니며, 기존 메시 기반의 카툰 제작본입니다.
'''
open(os.path.join(OUT,'사용방법.txt'),'w',encoding='utf-8').write(instructions)
text=bpy.data.texts['README - WARDROBE'];text.clear();text.write(instructions)
filepath=os.path.join(OUT,'engineer-modular-v1.blend')
bpy.context.view_layer.update()
bpy.data.libraries.write(filepath,{scene,text},fake_user=True)
for view,loc in [('front',(0,-5,.96)),('right',(5,0,.96)),('back',(0,5,.96)),('left',(-5,0,.96))]:
    aim(loc);scene.render.filepath=os.path.join(OUT,'engineer-modular-'+view+'.png');bpy.ops.render.render(scene=scene.name,write_still=True)
aim((0,-5,.96))
scene.render.filepath=os.path.join(OUT,'engineer-modular-front.png')
print('Saved editable model and four actual-mesh views.')
