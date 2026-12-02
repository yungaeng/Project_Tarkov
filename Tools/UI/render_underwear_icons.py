"""Render inventory underwear directly from unchanged runtime TKCHAR08 surfaces.

Run with Blender --background --factory-startup --python this-file.
No character exports, AI generation, game launch, or external references.
"""
import bpy
import hashlib
import json
import sys
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Tools/Characters'))
from audit_six_head_runtime import load_mesh

OUT = ROOT / 'Assets/ArtSource/UI/UnderwearMeshIcons20261203'
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 24
scene.render.resolution_x = scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.film_transparent = False
scene.view_settings.view_transform = 'Standard'
scene.world.use_nodes = True
background = next(n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND')
background.inputs['Color'].default_value = (.012, .014, .016, 1)
background.inputs['Strength'].default_value = .7

camera = bpy.data.objects.new('IconCamera', bpy.data.cameras.new('IconCamera'))
scene.collection.objects.link(camera)
camera.data.type = 'ORTHO'
scene.camera = camera
for name, position, energy, size in [
    ('Key', (-1.0, -1.7, 2.3), 35, 1.4),
    ('Fill', (1.2, -.8, 1.1), 18, 1.2),
    ('Rim', (.3, 1, 1.8), 25, 1),
]:
    light = bpy.data.lights.new(name, 'AREA')
    light.energy, light.size = energy, size
    obj = bpy.data.objects.new(name, light)
    scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector((0, 0, 1)) - obj.location).to_track_quat('-Z', 'Y').to_euler()

records = []
for name, role, tag, cell in [
    ('undershirt', 'CombatMedic', 3, 5),
    ('underpants', 'CombatMedic', 4, 6),
    ('trunks', 'KoreanSurvivor', 4, 15),
]:
    model = ROOT / 'Assets/Models/Player' / role / 'character.mesh'
    palette = model.with_name('equipment.png')
    _, vertices, indices = load_mesh(model)
    triangles = [indices[i:i+3] for i in range(0, len(indices), 3)
                 if all(vertices[j][16] == tag for j in indices[i:i+3])]
    used = sorted({j for tri in triangles for j in tri})
    mapping = {j: i for i, j in enumerate(used)}
    points = [(vertices[j][0] * .01, -vertices[j][2] * .01, vertices[j][1] * .01) for j in used]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], [tuple(mapping[j] for j in tri) for tri in triangles])
    mesh.update()
    uv = mesh.uv_layers.new()
    for loop in mesh.loops:
        uv.data[loop.index].uv = vertices[used[loop.vertex_index]][6:8]
    material = bpy.data.materials.new(name + '-runtime-palette')
    material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    texture = material.node_tree.nodes.new('ShaderNodeTexImage')
    texture.image = bpy.data.images.load(str(palette), check_existing=True)
    texture.interpolation = 'Closest'
    material.node_tree.links.new(texture.outputs['Color'], shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value = .8
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    center = sum((Vector(p) for p in points), Vector()) / len(points)
    low = Vector(tuple(min(p[a] for p in points) for a in range(3)))
    high = Vector(tuple(max(p[a] for p in points) for a in range(3)))
    target = (low + high) * .5
    camera.location = target + Vector((.10, -2, .12))
    camera.rotation_euler = (target - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.ortho_scale = max(high.x-low.x, high.z-low.z) * 1.4
    for other in scene.objects:
        if other.type == 'MESH':
            other.hide_render = other != obj
    path = OUT / (name + '.png')
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    records.append(dict(name=name, cell=cell, role=role, garment_tag=tag,
                        triangles=len(triangles), source_mesh=str(model.relative_to(ROOT)).replace('\\', '/'),
                        mesh_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
                        palette_sha256=hashlib.sha256(palette.read_bytes()).hexdigest(),
                        image=str(path.relative_to(ROOT)).replace('\\', '/'),
                        image_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))

bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'icons.blend'))
(OUT / 'render-manifest.json').write_text(json.dumps(dict(
    date='2026-12-03', method='Direct unchanged runtime garment geometry and equipment palette; orthographic Cycles render',
    external_references=[], generated_redesign=False, meshes_modified=False,
    representative_female='CombatMedic; other female roles retain their fitted body proportions',
    records=records, game_execution='not performed'), indent=2), encoding='utf-8')
print('UNDERWEAR_ICONS_RENDERED', json.dumps(records))
