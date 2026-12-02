"""Inspect the saved native wardrobe from four angles without editing it."""
import bpy, sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Tools/Characters'))
from audit_six_head_runtime import load_mesh
SOURCE=ROOT/'Assets/ArtSource/Characters/SixHead'
bpy.ops.wm.open_mainfile(filepath=str(SOURCE/'thong-wardrobe.blend'))
scene=bpy.context.scene
for obj in scene.objects:
    if obj.type=='MESH':obj.hide_render=True
roles=['CombatMedic','FacilitiesEngineer','FitnessTrainer']
for index,role in enumerate(roles):
    for tag in (0,4):
        current=bpy.data.objects[role+'.'+str(tag)]
        current.hide_render=False
        current.location.x=index*1.1+.27
        previous=current.copy();previous.data=current.data.copy()
        previous.name=role+'.before.'+str(tag)
        scene.collection.objects.link(previous)
        previous.location.x=index*1.1-.27
        if tag==4:
            _,vertices,indices=load_mesh(ROOT/'.build/thong-underwear-20261203'/(role+'.mesh'))
            selected=[vertices[j] for i in range(0,len(indices),3) if all(vertices[j][16]==4 for j in indices[i:i+3]) for j in indices[i:i+3]]
            mesh=bpy.data.meshes.new(role+'.before-underpants')
            mesh.from_pydata([(v[0]*.01,-v[2]*.01,v[1]*.01) for v in selected],[],[tuple(range(i,i+3)) for i in range(0,len(selected),3)])
            mesh.update();uv=mesh.uv_layers.new()
            for loop in mesh.loops:uv.data[loop.index].uv=selected[loop.vertex_index][6:8]
            for material in current.data.materials:mesh.materials.append(material)
            previous.data=mesh
scene.render.engine='CYCLES';scene.cycles.samples=24
scene.render.resolution_x=2400;scene.render.resolution_y=650;scene.render.resolution_percentage=100
scene.view_settings.view_transform='Standard'
camera=scene.camera;camera.data.type='ORTHO';camera.data.ortho_scale=3.4
target=Vector((1.1,0,.98))
for name,direction in [('front',(0,-8,.3)),('rear',(0,8,.3))]:
    camera.location=target+Vector(direction)
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(SOURCE/('thong-comparison-'+name+'.png'))
    bpy.ops.render.render(write_still=True)
# Both profiles are arranged in screen space so each character stays visible.
for name,sign in [('left',-1),('right',1)]:
    for obj in scene.objects:
        if obj.type=='MESH' and not obj.hide_render:
            obj.location.y=(obj.location.x-1.1)*sign
            obj.location.x=1.1
    camera.location=target+Vector((sign*8,0,.3))
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(SOURCE/('thong-comparison-'+name+'.png'))
    bpy.ops.render.render(write_still=True)
    for obj in scene.objects:
        if obj.type=='MESH' and not obj.hide_render:
            obj.location.x=1.1+obj.location.y/sign;obj.location.y=0
