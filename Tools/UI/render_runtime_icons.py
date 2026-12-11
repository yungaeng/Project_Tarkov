"""Blender background: render the 18 inventory IDs from runtime geometry/palettes.

Writes individual source tiles; pack_runtime_ui.py assembles the 4x5 atlas.
Does not edit character meshes or the live Blender scene.
"""
import bpy
import json
import math
import sys
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Tools/Characters'))
from audit_six_head_runtime import load_mesh
OUT = ROOT / 'Assets/ArtSource/UI/RuntimeStyle20261211'
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 16
scene.render.resolution_x = scene.render.resolution_y = 256
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.film_transparent = True
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'Medium High Contrast'
scene.view_settings.exposure = .65
scene.world.color = (.06, .07, .06)
camera = bpy.data.objects.new('IconCamera', bpy.data.cameras.new('IconCamera'))
scene.collection.objects.link(camera)
camera.data.type = 'ORTHO'
scene.camera = camera
for name, position, energy in [('Key',(-3,-4,5),260),('Fill',(4,-2,3),120)]:
    light = bpy.data.lights.new(name,'AREA')
    light.energy, light.size = energy, 4
    obj = bpy.data.objects.new(name,light)
    scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (-obj.location).to_track_quat('-Z','Y').to_euler()

def solid(name,color):
    mat=bpy.data.materials.new(name);mat.diffuse_color=(*color,1)
    mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=.85
    return mat

def textured(name,path):
    mat=solid(name,(.5,.5,.5))
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(path),check_existing=True)
    tex.interpolation='Closest'
    mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    return mat

def geometry(name,points,faces,uvs=None,material=None):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(points,[],faces);mesh.update()
    if uvs:
        layer=mesh.uv_layers.new()
        for loop in mesh.loops:layer.data[loop.index].uv=uvs[loop.vertex_index]
    obj=bpy.data.objects.new(name,mesh);scene.collection.objects.link(obj)
    if material:mesh.materials.append(material)
    return obj

def garment(name,role,tag):
    folder=ROOT/'Assets/Models/Player'/role
    _,verts,indices=load_mesh(folder/'character.mesh')
    tris=[indices[i:i+3] for i in range(0,len(indices),3) if all(verts[j][16]==tag for j in indices[i:i+3])]
    assert tris,(name,role,tag)
    used=sorted({j for t in tris for j in t});mapping={j:i for i,j in enumerate(used)}
    return geometry(name,[(verts[j][0]*.01,-verts[j][2]*.01,verts[j][1]*.01) for j in used],
        [tuple(mapping[j] for j in t) for t in tris],[verts[j][6:8] for j in used],
        textured(name,folder/'equipment.png'))

def objfile(name,file,palette):
    points=[];uv=[];faces=[];loopuv=[]
    for line in file.read_text().splitlines():
        p=line.split()
        if not p:continue
        if p[0]=='v':points.append((float(p[1]),-float(p[3]),float(p[2])))
        elif p[0]=='vt':uv.append(tuple(map(float,p[1:3])))
        elif p[0]=='f':
            faces.append([int(v.split('/')[0])-1 for v in p[1:]])
            loopuv.extend([uv[int(v.split('/')[1])-1] for v in p[1:]])
    result=geometry(name,points,faces,material=textured(name,palette))
    layer=result.data.uv_layers.new()
    for loop in result.data.loops:layer.data[loop.index].uv=loopuv[loop.index]
    return result

def box(name,location,size,color):
    bpy.ops.mesh.primitive_cube_add(size=1,location=location)
    ob=bpy.context.object;ob.name=name;ob.dimensions=size;ob.data.materials.append(solid(name,color))
    return ob

records=[]
names=['bandage','water','ammo','shirt','trousers','undershirt','underpants','vest','helmet','backpack','boots','rifle','magazine','pistol','pistol_magazine','trunks','food','hotpants']
for cell,name in enumerate(names):
    for ob in list(scene.objects):
        if ob.type=='MESH':bpy.data.objects.remove(ob,do_unlink=True)
    if cell in (0,1,2,11,12,13,14):
        files={0:'Bandage',1:'WaterBottle',2:'AmmoTin',11:'WorldRifle',12:'WorldMagazine',13:'WorldPistol',14:'WorldPistolMagazine'}
        folder=ROOT/'Assets/Models/Items'
        palette=(ROOT/'Assets/Models/Weapons'/('K2Palette.png' if cell in (11,12) else 'PistolPalette.png')) if cell in (11,12,13,14) else folder/'SupplyPalette.png'
        objfile(name,folder/(files[cell]+'.obj'),palette)
        if cell==1:objfile('water-shell',folder/'WaterBottleShell.obj',folder/'SupplyPalette.png')
        if cell in (11,13):objfile('inserted-magazine',folder/('WorldRifleInsertedMagazine.obj' if cell==11 else 'WorldPistolInsertedMagazine.obj'),palette)
        source='Models/Items/'+files[cell]+'.obj'
    elif cell==9:
        # Same ring geometry and dimensions as CharacterVisual::CreateBackpackShell.
        heights=[-.28,-.25,-.19,.18,.23,.25];widths=[.12,.17,.19,.18,.16,.11];depths=[.065,.105,.12,.115,.09,.055]
        points=[]
        for r in range(6):
            for i in range(24):
                a=i*2*math.pi/24;c=math.cos(a);s=math.sin(a)
                points.append((widths[r]*math.copysign(abs(c)**.5,c),-depths[r]*math.copysign(abs(s)**.5,s),heights[r]))
        faces=[(r*24+i,(r+1)*24+i,(r+1)*24+(i+1)%24,r*24+(i+1)%24) for r in range(5) for i in range(24)]
        faces.extend([tuple(range(23,-1,-1)),tuple(range(120,144))])
        geometry(name,points,faces,material=solid(name,(.22,.25,.17)))
        box('admin',(0,.13,.105),(.27,.055,.13),(.26,.29,.20))
        box('utility',(0,.145,-.12),(.29,.08,.22),(.20,.23,.15))
        for s in (-1,1):box('side',(s*.20,0,-.10),(.075,.16,.23),(.22,.25,.17))
        for z in (-.19,-.13,-.07):box('webbing',(0,.19,z),(.27,.012,.018),(.31,.32,.23))
        box('handle',(0,0,.265),(.12,.035,.025),(.12,.14,.09))
        source='CharacterVisual.cpp/CreateBackpackShell and Render backpack parts'
    elif cell==16:
        box('ration',(0,0,0),(.16,.06,.25),(.42,.38,.23))
        box('seal',(0,0,.128),(.16,.065,.014),(.62,.61,.50))
        source='Food UI ration silhouette in runtime muted palette (no separate world mesh)'
    else:
        role='CombatMedic' if cell in (5,6,17) else 'KoreanSurvivor'
        tags={3:1,4:2,5:3,6:4,7:6,8:7,10:8,15:4,17:10}
        garment(name,role,tags[cell]);source=f'Models/Player/{role}/character.mesh tag {tags[cell]}'
    meshes=[o for o in scene.objects if o.type=='MESH']
    if cell in (11,12,13,14):
        for ob in meshes:
            ob.rotation_euler.z=-math.pi*.5
    bpy.context.view_layer.update()
    points=[o.matrix_world@Vector(p) for o in meshes for p in o.bound_box]
    low=Vector(tuple(min(p[a] for p in points) for a in range(3)))
    high=Vector(tuple(max(p[a] for p in points) for a in range(3)))
    target=(low+high)*.5
    # Fixed frontal three-quarter view, weapons remain horizontal in their runtime axes.
    camera.location=target+Vector((.1,-.35,3) if cell in (11,12,13,14) else (.45,-3,.35))
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale=max(high.x-low.x,high.z-low.z,high.y-low.y)*1.5
    scene.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True)
    records.append(dict(cell=cell,name=name,source=source))
(OUT/'icons-manifest.json').write_text(json.dumps(dict(columns=4,rows=5,tiles=records),indent=2),encoding='utf-8')
print('RUNTIME_ICONS_DONE',len(records))
