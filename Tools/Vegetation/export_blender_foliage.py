"""Export the authored Blender foliage as normalized, Y-up instanced runtime meshes."""
import hashlib
import json
import struct
from pathlib import Path

import bpy
from PIL import Image

ASSETS = Path(__file__).resolve().parents[2] / "Assets"


def export(name):
    source = ASSETS / "ArtSource" / "Vegetation" / (name + ".blend")
    bpy.ops.wm.open_mainfile(filepath=str(source))
    obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    mesh = obj.data
    mesh.calc_loop_triangles()
    height = max(v.co.z for v in mesh.vertices)
    folder = ASSETS / "Models" / "Vegetation" / name
    folder.mkdir(exist_ok=True)
    palette = Image.new("RGB", (len(mesh.materials) * 16, 1))
    for i, material in enumerate(mesh.materials):
        rgb = tuple(round(255 * (1.055 * c ** (1/2.4) - .055)) for c in material.diffuse_color[:3])
        palette.paste(rgb, (16*i, 0, 16*i+16, 1))
    palette.save(folder / "palette.png")
    positions = [(v.co.x/height, v.co.z/height, -v.co.y/height) for v in mesh.vertices]
    bounds = [f(axis) for f in (min,max) for axis in zip(*positions)]
    records = []
    for lod in range(2):
        vertices = {}
        indices = []
        for tri in mesh.loop_triangles:
            groups = [obj.vertex_groups[mesh.vertices[i].groups[0].group].name for i in tri.vertices]
            # Discard whole leaves/blades at distance so silhouettes stay intact.
            moving = next((g for g in groups if g.startswith(("Leaf.","Blade.","Tip."))), "")
            if lod and moving and int(moving.split(".")[-1]) % 2 == 0:
                continue
            n = tri.normal
            u = (tri.material_index + .5) / len(mesh.materials)
            for i, group in zip(tri.vertices, groups):
                flex = 0.
                if group.startswith("Leaf."):
                    bone = obj.parent.data.bones[group]
                    flex = (mesh.vertices[i].co-bone.head_local).length / height
                key = (*positions[i], n.x, n.z, -n.y, u, flex)
                indices.append(vertices.setdefault(key,len(vertices)))
        data = struct.pack("<II",len(vertices),len(indices))
        data += b"".join(struct.pack("<8f",*v) for v in vertices)
        data += struct.pack(f"<{len(indices)}I",*indices)
        filename = f"lod{lod}.bin"
        (folder/filename).write_bytes(data)
        (folder/f"lod{lod}.txt").write_text(" ".join(map(str,bounds))+"\n"+filename+" palette.png\n",encoding="ascii")
        records.append({"triangles":len(indices)//3})
    files = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.suffix in (".bin",".txt",".png")}
    (folder/"conversion.json").write_text(json.dumps({"source":source.name,"lods":records,"files":files},indent=2))
    print(name,records)


for asset in ("GrassTuft","WaistShrub","SlenderSapling"):
    export(asset)
