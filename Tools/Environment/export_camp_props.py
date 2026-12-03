"""Bake the Blender camp props into 24 FPS mesh frames for the game renderer."""
import struct
from pathlib import Path

import bpy
from mathutils import Vector

assets = Path(__file__).resolve().parents[2] / "Assets"
bpy.ops.wm.open_mainfile(filepath=str(assets / "ArtSource/Environment/CampProps.blend"))
scene = bpy.context.scene
for collection in scene.collection.children:
    name = collection.name[3:].replace(" ", "")
    objects = [obj for obj in collection.objects if obj.type == "MESH"]
    origin = Vector(({"BurnBarrel": -3.9, "FieldTent": 0, "Campfire": 3.8}[name], 0, 0))
    data = bytearray()
    vertex_count = 0
    for frame in range(1, 97):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        frame_count = 0
        for obj in objects:
            evaluated = obj.evaluated_get(graph)
            mesh = evaluated.data
            mesh.calc_loop_triangles()
            animated_color = obj.name.startswith(("Flame block", "Flame flake"))
            normal_matrix = evaluated.matrix_world.to_3x3().inverted().transposed()
            for triangle in mesh.loop_triangles:
                normal = (normal_matrix @ triangle.normal).normalized()
                color = evaluated.color if animated_color else mesh.materials[triangle.material_index].diffuse_color
                for index in triangle.vertices:
                    p = evaluated.matrix_world @ mesh.vertices[index].co - origin
                    data.extend(struct.pack("<10f", p.x, p.z, -p.y, normal.x, normal.z, -normal.y,
                                            *color[:3], float(animated_color)))
                    frame_count += 1
        if frame == 1:
            vertex_count = frame_count
        assert frame_count == vertex_count and 0 < frame_count < 1500
    path = assets / "Models/CampProps" / (name + ".bin")
    path.write_bytes(struct.pack("<II", 96, vertex_count) + data)
    print(name, vertex_count // 3, "triangles", path.stat().st_size, "bytes")
