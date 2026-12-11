"""Render actual runtime torso/underwear bytes: medic, prior trainer, current trainer."""
import bpy,sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'.build/trainer-underwear-20261211'
sys.path.insert(0,str(Path(__file__).parent))
from audit_six_head_runtime import load_mesh

def run(include_after=True):
    OUT.mkdir(parents=True,exist_ok=True)
    source=bpy.context.window.scene;scene=bpy.data.scenes.new('Underwear comparison: medic - trainer before - after');bpy.context.window.scene=scene
    scene.world=source.world
    entries=[('Medic',ROOT/'Assets/Models/Player/CombatMedic/character.mesh','CombatMedic'),
             ('Before',OUT/'before-package/character.mesh','FitnessTrainer')]
    if include_after:entries.append(('After',ROOT/'Assets/Models/Player/FitnessTrainer/character.mesh','FitnessTrainer'))
    objects=[]
    for label,path,role in entries:
        joints,verts,indices=load_mesh(path)
        coords=[(v[0]*.01,-v[2]*.01,v[1]*.01) for v in verts]
        faces=[indices[i:i+3] for i in range(0,len(indices),3) if verts[indices[i]][16] in (0,3,4)
               and any(abs(verts[j][0])<27 and 75<verts[j][1]<153 for j in indices[i:i+3])]
        me=bpy.data.meshes.new(label);me.from_pydata(coords,[],faces);me.update();o=bpy.data.objects.new(label,me);scene.collection.objects.link(o);objects.append(o)
        uv=me.uv_layers.new()
        for loop in me.loops:uv.data[loop.index].uv=verts[loop.vertex_index][6:8]
        for filename in ['character.png','equipment.png']:
            m=bpy.data.materials.new(label+filename);m.use_nodes=True;bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Roughness'].default_value=.8
            t=m.node_tree.nodes.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(ROOT/'Assets/Models/Player'/role/filename),check_existing=True);m.node_tree.links.new(t.outputs['Color'],bs.inputs['Base Color']);me.materials.append(m)
        for p in me.polygons:p.material_index=int(verts[p.vertices[0]][16]!=0)
    for loc,power in [((1,-4,4),700),((-3,2,3),900)]:
        data=bpy.data.lights.new('Review softbox','AREA');data.energy=power;data.size=4;o=bpy.data.objects.new('Review softbox',data);scene.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector((0,0,1.2))-o.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.objects.new('Comparison camera',bpy.data.cameras.new('Comparison camera'));scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.58*len(entries)
    scene.render.engine='CYCLES';scene.cycles.samples=20;scene.render.resolution_x=600*len(entries);scene.render.resolution_y=900;scene.render.resolution_percentage=100
    for view,eye in [('front',(0,-4,1.18)),('back',(0,4,1.18)),('left',(-4,0,1.18)),('right',(4,0,1.18))]:
        cam.location=eye;cam.rotation_euler=(Vector((0,0,1.18))-cam.location).to_track_quat('-Z','Y').to_euler();right=cam.rotation_euler.to_quaternion()@Vector((1,0,0))
        for i,o in enumerate(objects):o.location=right*((i-(len(objects)-1)/2)*.58)
        scene.render.filepath=str(OUT/(('comparison-' if include_after else 'before-')+view+'.png'));bpy.ops.render.render(write_still=True)
    bpy.context.window.scene=source
    print(str(OUT))

if __name__=='__main__':run()
