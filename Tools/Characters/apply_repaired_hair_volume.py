"""Apply the offline-verified closed surface in Blender and make honest reviews.

Run against trainer-hair-four-view-solid.blend with Blender's Text Editor or:
  blender --background <that.blend> --python <this.py>
Original body, images and all planar source frames are preserved. Comparison
renders isolate the hair and fitting bust so the original body cannot obscure
the hair in a side camera.
"""
import bpy
import bmesh
import numpy as np
import json
import hashlib
from pathlib import Path
from mathutils import Vector

ROOT = Path(r'F:\Git Repository\Project_Tarkov')
OUT = ROOT / 'Assets/ArtSource/Characters/ProjectedFive/02_Trainer_Hair'
PLY = OUT / 'DesignTrace/hair-closed-isosurface.ply'
REVIEW = OUT / 'Review/ClosedProjection'
REVIEW.mkdir(parents=True, exist_ok=True)
base = bpy.data.objects.get('Trainer_Bald.ConnectedMesh')
if base is None:
    raise RuntimeError('Open trainer-hair-four-view-solid.blend before running this script.')
if not PLY.is_file():
    raise RuntimeError('Offline repaired surface is missing: ' + str(PLY))
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')


def digest(ob):
    coordinates = np.array([v.co[:] for v in ob.data.vertices], dtype=np.float64)
    return hashlib.sha256(coordinates.tobytes()).hexdigest()


original_body_hash = digest(base)
frames = [bpy.data.objects['Hair.Frame.' + name]
          for name in ['Front', 'Left', 'Back', 'Right']]
original_frames = {ob.name: digest(ob) for ob in frames}
with PLY.open('rb') as handle:
    vertex_count = face_count = None
    while True:
        line = handle.readline().decode('ascii').strip()
        if line.startswith('element vertex '):
            vertex_count = int(line.split()[-1])
        elif line.startswith('element face '):
            face_count = int(line.split()[-1])
        elif line == 'end_header':
            break
        elif not line:
            raise RuntimeError('Invalid PLY header')
    coordinates = np.fromfile(handle, dtype='<f4', count=vertex_count * 3)
    records = np.fromfile(handle, dtype=np.dtype([('count', 'u1'), ('v', '<i4', (3,))]),
                          count=face_count)
if len(coordinates) != vertex_count * 3 or len(records) != face_count:
    raise RuntimeError('Truncated PLY data')
if not np.all(records['count'] == 3):
    raise RuntimeError('Non-triangle PLY data')

mesh = bpy.data.meshes.new('Hair.ClosedProjection.Mesh')
mesh.vertices.add(vertex_count)
mesh.vertices.foreach_set('co', coordinates)
mesh.loops.add(face_count * 3)
mesh.loops.foreach_set('vertex_index', records['v'].ravel())
mesh.polygons.add(face_count)
mesh.polygons.foreach_set('loop_start', np.arange(face_count, dtype=np.int32) * 3)
mesh.polygons.foreach_set('loop_total', np.full(face_count, 3, dtype=np.int32))
mesh.update()
collection = bpy.data.collections.new('HAIR_07_Closed_Projection_Mesh')
bpy.context.scene.collection.children.link(collection)
ob = bpy.data.objects.new('Hair.ClosedProjection', mesh)
collection.objects.link(ob)
ob.location = (1.05, 0, 0)
material = bpy.data.materials.get('Hair neutral modelling clay')
if material:
    mesh.materials.append(material)
for item in bpy.context.scene.objects:
    item.select_set(False)
ob.select_set(True)
bpy.context.view_layer.objects.active = ob


def health(data):
    bm = bmesh.new()
    bm.from_mesh(data)
    result = {
        'vertices': len(bm.verts),
        'faces': len(bm.faces),
        'boundary_edges': sum(edge.is_boundary for edge in bm.edges),
        'nonmanifold_edges': sum(not edge.is_manifold for edge in bm.edges),
    }
    bm.free()
    return result


raw_health = health(mesh)
if raw_health['nonmanifold_edges']:
    raise RuntimeError('Raw surface failed Blender topology validation: ' + str(raw_health))
backup = mesh.copy()
target_faces = 9000
ratios = [min(1, target_faces / max(face_count, 1)), .15, .35, 1.0]
accepted = False
for ratio in dict.fromkeys(ratios):
    ob.data = backup.copy()
    if ratio < 1:
        modifier = ob.modifiers.new('Low polygon silhouette preservation', 'DECIMATE')
        modifier.ratio = ratio
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    reduced_health = health(ob.data)
    if reduced_health['nonmanifold_edges'] == 0:
        accepted = True
        break
if not accepted:
    raise RuntimeError('No closed reduction candidate; no completion file saved')
for face in ob.data.polygons:
    face.use_smooth = False
bm = bmesh.new()
bm.from_mesh(ob.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(ob.data)
bm.free()

for name in ['HAIR_03_Editable_Lock_Volumes', 'HAIR_05_Design_Projection_Surface_Volumes',
             'HAIR_06_FourView_Reconstructed_Solid']:
    previous = bpy.data.collections.get(name)
    if previous:
        previous.hide_viewport = True
        previous.hide_render = True
for frame in frames:
    frame.hide_set(False)
    frame.hide_select = True
assert original_body_hash == digest(base), 'Body geometry changed'
assert original_frames == {frame.name: digest(frame) for frame in frames}, 'Source frame changed'

ob['construction'] = 'Closed isosurface of original, unchanged four-view silhouette occupancy'
ob['original_body_unchanged'] = True
ob['original_planar_frames_unchanged'] = True
ob['status'] = 'Topology checked; rendered reference comparison still requires visual inspection'
scene = bpy.context.scene
scene.camera = bpy.data.objects['Hair.ThreeQuarter']
result_path = OUT / 'trainer-hair-four-view-repaired.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(result_path))

# Side by side, rather than an overlay that could hide mismatches. The exact
# original UV crop is copied only for rendering; original reference objects,
# materials, cameras and transforms are restored afterwards.
render_states = {item: item.hide_render for item in scene.objects}
old_camera = scene.camera
old_resolution = (scene.render.resolution_x, scene.render.resolution_y,
                  scene.render.resolution_percentage)
proxy = bpy.data.objects.get('Hair.FitBust.ReferenceOnly')
review_collection = bpy.data.collections.new('HAIR_08_Temporary_Render_Comparison')
scene.collection.children.link(review_collection)
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.render.resolution_percentage = 100
try:
    for name in ['Front', 'Left', 'Back', 'Right']:
        original_camera = bpy.data.objects['Hair.Ortho.' + name]
        camera = original_camera.copy()
        camera.data = original_camera.data.copy()
        review_collection.objects.link(camera)
        screen_right = camera.rotation_euler.to_quaternion() @ Vector((1, 0, 0))
        camera.location += screen_right * .28
        camera.data.ortho_scale = .66
        reference = bpy.data.objects['Hair.Original.' + name].copy()
        reference.data = reference.data.copy()
        review_collection.objects.link(reference)
        reference.location += screen_right * .56
        reference.hide_set(False)
        copied_material = reference.data.materials[0].copy()
        reference.data.materials.clear()
        reference.data.materials.append(copied_material)
        for node in copied_material.node_tree.nodes:
            if node.type == 'MATH' and node.operation == 'MULTIPLY':
                node.inputs[1].default_value = 1
        for item in scene.objects:
            if item.type == 'MESH':
                item.hide_render = item not in [ob, proxy, reference]
        scene.camera = camera
        scene.render.filepath = str(REVIEW / ('mesh-versus-original-' + name.lower() + '.png'))
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(reference, do_unlink=True)
        bpy.data.objects.remove(camera, do_unlink=True)
    for item in scene.objects:
        if item.type == 'MESH':
            item.hide_render = item not in [ob, proxy]
    scene.camera = old_camera
    scene.render.resolution_x = scene.render.resolution_y = 1000
    scene.render.filepath = str(REVIEW / 'actual-hair-three-quarter.png')
    bpy.ops.render.render(write_still=True)
finally:
    for item, state in render_states.items():
        if item.name in scene.objects:
            item.hide_render = state
    scene.camera = old_camera
    (scene.render.resolution_x, scene.render.resolution_y,
     scene.render.resolution_percentage) = old_resolution
    bpy.data.collections.remove(review_collection)

audit = {
    'input_surface': str(PLY),
    'raw_surface_topology': raw_health,
    'reduced_surface_topology': health(ob.data),
    'body_unchanged': original_body_hash == digest(base),
    'source_frames_unchanged': original_frames == {frame.name: digest(frame) for frame in frames},
    'render_directory': str(REVIEW),
    'render_isolation': 'Only corrected hair, fitting bust, and independent original reference crop',
    'status': 'Repair applied and comparisons rendered; agent visual inspection required',
}
(OUT / 'DesignTrace/blender-closed-repair-audit.json').write_text(json.dumps(audit, indent=2), encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(result_path))
print('REPAIRED_HAIR_REVIEW_READY', json.dumps(audit))
