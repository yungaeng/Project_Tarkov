"""Blender background: stage approved TRELLIS.2 trees; never install implicitly.

Preserves downloaded GLBs, packs an editable Blend, creates flat-shaded LODs,
and stages the existing Vegetation indexed format with matching RGBA textures.
"""
import bpy
import numpy as np
import json, struct, zlib, hashlib, math
from pathlib import Path
from mathutils import Vector, Matrix

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'Assets/ArtSource/Vegetation/Trellis2'
STAGE = ROOT/'.build/trellis2-trees-20261203'
STAGE.mkdir(parents=True, exist_ok=True)
EDIT = SOURCE/'Prepared20261203'
EDIT.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
report = {'status':'staged-not-installed', 'assets':{}}
basis = Matrix(((1,0,0),(0,0,1),(0,-1,0)))

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def png(path, pixels):
    h,w,_ = pixels.shape
    def chunk(kind, data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    raw = b''.join(b'\0'+row.tobytes() for row in pixels)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw,6))+chunk(b'IEND',b''))

near_objects=[]
for kind, runtime_name, budgets, xpos in [
    ('pine','pine_tree_01',(2000,400),-0.55),
    ('broadleaf','tree_small_02',(2800,650),0.55),
]:
    glb=SOURCE/'Generated20261203'/kind/'cuda'/f'{kind}-trellis2-original.glb'
    previous=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    meshes=[o for o in bpy.data.objects if o not in previous and o.type=='MESH']
    assert meshes, f'No mesh in {glb}'
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes: obj.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    bpy.ops.object.join()
    original=bpy.context.object
    original.name=kind+'_TRELLIS_original'
    original.data.transform(original.matrix_world)
    original.matrix_world=Matrix.Identity(4)
    low=Vector((min(v.co.x for v in original.data.vertices),min(v.co.y for v in original.data.vertices),min(v.co.z for v in original.data.vertices)))
    high=Vector((max(v.co.x for v in original.data.vertices),max(v.co.y for v in original.data.vertices),max(v.co.z for v in original.data.vertices)))
    height=high.z-low.z
    assert height>0.01
    roots=[v.co for v in original.data.vertices if v.co.z<=low.z+height*.008]
    anchor=sum(roots,Vector())/len(roots)
    for v in original.data.vertices:
        v.co=(v.co-Vector((anchor.x,anchor.y,low.z)))/height
    original.data.update()
    original.hide_render=True
    original.hide_set(True)
    target=STAGE/'runtime'/runtime_name
    target.mkdir(parents=True,exist_ok=True)
    textures={}
    texture_dir=glb.parent/'textures'
    texture_mapping=json.loads((texture_dir/'mapping.json').read_text())
    for index, material in enumerate(original.data.materials):
        bsdf=next(n for n in material.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        links=bsdf.inputs['Base Color'].links
        image=links[0].from_node.image if links and links[0].from_node.type=='TEX_IMAGE' else None
        if image and str(index) in texture_mapping:
            image=bpy.data.images.load(str(texture_dir/f'image{texture_mapping[str(index)]}.png'),check_existing=True)
            links[0].from_node.image=image
        name=f'lowpoly_color_{index}.png'
        if image:
            old_space=image.colorspace_settings.name
            image.colorspace_settings.name='Non-Color'
            pixels=np.empty(image.size[0]*image.size[1]*4,dtype=np.float32)
            image.pixels.foreach_get(pixels)
            pixels=np.clip(pixels.reshape(image.size[1],image.size[0],4)*255+.5,0,255).astype(np.uint8)
            image.colorspace_settings.name=old_space
            # Bottom-first PNG matches stb_image upload without vertical flip.
            png(target/name,pixels)
        else:
            color=list(bsdf.inputs['Base Color'].default_value)
            pixels=np.array([[color]],dtype=float)
            pixels[:,:,:3]=np.where(pixels[:,:,:3]<=.0031308,pixels[:,:,:3]*12.92,1.055*pixels[:,:,:3]**(1/2.4)-.055)
            png(target/name,np.clip(pixels*255+.5,0,255).astype(np.uint8))
        textures[index]=name
        # The game foliage shader is diffuse-only. Disconnect generated PBR
        # channels, including WebP ORM nodes unsupported by this Blender build.
        for socket in ('Metallic','Roughness','Normal'):
            for link in list(bsdf.inputs[socket].links):material.node_tree.links.remove(link)
        bsdf.inputs['Metallic'].default_value=0
        bsdf.inputs['Roughness'].default_value=.9
    entry={'source':str((EDIT/'trees.blend').relative_to(ROOT)).replace('\\','/'),
           'generationSource':str(glb.relative_to(ROOT)).replace('\\','/'), 'generationSha256':sha(glb),
           'license':'AI-generated asset; see Assets/ArtSource/Vegetation/Trellis2/README.md',
           'originalTriangles':sum(len(p.vertices)-2 for p in original.data.polygons),
           'normalStyle':'flat per triangle', 'lods':[]}
    bounds_low=np.full(3,np.inf);bounds_high=np.full(3,-np.inf)
    for lod,budget in enumerate(budgets):
        obj=original.copy();obj.data=original.data.copy();bpy.context.collection.objects.link(obj)
        obj.name=f'{kind}_LOD{lod}'
        obj.hide_set(False);obj.hide_render=False
        bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.remove_doubles(threshold=0.000001)
        bpy.ops.object.mode_set(mode='OBJECT')
        triangles=sum(len(p.vertices)-2 for p in obj.data.polygons)
        modifier=obj.modifiers.new('Runtime polygon budget','DECIMATE')
        modifier.ratio=min(1,budget/triangles)
        modifier.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        for face in obj.data.polygons: face.use_smooth=False
        obj.data.calc_loop_triangles()
        groups={}
        for tri in obj.data.loop_triangles:
            points=[basis@obj.data.vertices[i].co for i in tri.vertices]
            normal=(points[1]-points[0]).cross(points[2]-points[0])
            if normal.length_squared<1e-18:continue
            normal.normalize()
            group=groups.setdefault(tri.material_index,{'vertices':[],'indices':[],'lookup':{}})
            for point,loop in zip(points,tri.loops):
                uv=obj.data.uv_layers.active.data[loop].uv if obj.data.uv_layers.active else Vector((.5,.5))
                vertex=tuple(point)+tuple(normal)+tuple(uv)
                if vertex not in group['lookup']:
                    group['lookup'][vertex]=len(group['vertices']);group['vertices'].append(vertex)
                group['indices'].append(group['lookup'][vertex])
                bounds_low=np.minimum(bounds_low,point);bounds_high=np.maximum(bounds_high,point)
        parts=[];triangles=0
        for index,g in sorted(groups.items()):
            binary=f'lod{lod}_{index}.bin'
            vertices=np.asarray(g['vertices'],dtype='<f4');indices=np.asarray(g['indices'],dtype='<u4')
            assert np.isfinite(vertices).all() and len(indices)%3==0
            (target/binary).write_bytes(struct.pack('<II',len(vertices),len(indices))+vertices.tobytes()+indices.tobytes())
            parts.append([binary,textures[index]]);triangles+=len(indices)//3
        entry['lods'].append({'parts':parts,'triangles':triangles,'source_objects':[obj.name]})
        obj.location.x=xpos
        if lod==0:near_objects.append(obj)
        else:obj.hide_render=True;obj.hide_set(True)
    entry['bounds']=[bounds_low.tolist(),bounds_high.tolist()]
    for lod,info in enumerate(entry['lods']):
        (target/f'lod{lod}.txt').write_text(' '.join(map(str,[*bounds_low,*bounds_high]))+'\n'+''.join(a+' '+b+'\n' for a,b in info['parts']),encoding='utf8')
    entry['files']={p.name:sha(p) for p in sorted(target.iterdir()) if p.suffix in {'.bin','.txt','.png'}}
    (target/'conversion.json').write_text(json.dumps(entry,indent=2)+'\n',encoding='utf8')
    report['assets'][runtime_name]=entry
    print(kind,entry['originalTriangles'],'->',[x['triangles'] for x in entry['lods']],flush=True)

for image in bpy.data.images:
    if image.source=='FILE':image.pack()
world=bpy.data.worlds.new('Neutral preview');scene.world=world;world.use_nodes=True
world.node_tree.nodes.get('Background').inputs[0].default_value=(.18,.2,.23,1)
world.node_tree.nodes.get('Background').inputs[1].default_value=.65
for name,location,energy,size in [('Key',(-3,-4,5),350,4),('Fill',(3,-1,3),150,3)]:
    light=bpy.data.lights.new(name,'AREA');light.energy=energy;light.shape='DISK';light.size=size
    obj=bpy.data.objects.new(name,light);scene.collection.objects.link(obj);obj.location=location
    obj.rotation_euler=(Vector((0,0,.5))-obj.location).to_track_quat('-Z','Y').to_euler()
camera=bpy.data.objects.new('Review camera',bpy.data.cameras.new('Review camera'))
scene.collection.objects.link(camera);scene.camera=camera
camera.location=(1.8,-5,2.1);camera.rotation_euler=(Vector((0,0,.52))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.type='ORTHO';camera.data.ortho_scale=2.2
scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=24
scene.render.resolution_x=1440;scene.render.resolution_y=900;scene.render.resolution_percentage=100
scene.view_settings.view_transform='Standard'
scene.render.image_settings.file_format='PNG'
bpy.ops.wm.save_as_mainfile(filepath=str(EDIT/'trees.blend'))
scene.render.filepath=str(EDIT/'trees-front.png');bpy.ops.render.render(write_still=True)
camera.location=(1.8,5,2.1);camera.rotation_euler=(Vector((0,0,.52))-camera.location).to_track_quat('-Z','Y').to_euler()
scene.render.filepath=str(EDIT/'trees-rear.png');bpy.ops.render.render(write_still=True)
(STAGE/'preparation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print('Prepared trees; runtime assets have not been changed.',flush=True)
