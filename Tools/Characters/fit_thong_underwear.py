"""Local runtime garment-4 correction; all other vertex bytes are preserved."""
import bpy, hashlib, json, struct, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_six_head_runtime import load_mesh
from underwear_shape import fit_thong
SOURCE = ROOT/'Assets/ArtSource/Characters/SixHead'
BACKUP = ROOT/'.build/thong-underwear-20261203'
BACKUP.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(SOURCE/'wardrobe.blend'))
manifest_path = SOURCE/'wardrobe-manifest.json'
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
report = []
for entry in manifest['characters']:
    role = entry['role']
    if role in ('KoreanSurvivor', 'GoldenMerchant'):
        continue
    path = ROOT/'Assets/Models/Player'/role/'character.mesh'
    backup = BACKUP/(role+'.mesh')
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    raw = backup.read_bytes()
    joints, vertices, indices = load_mesh(backup)
    offset = 20 + sum(4+len(j['name'].encode('ascii'))+16 for j in joints)
    selected = [vertices[j] for i in range(0, len(indices), 3)
                if all(vertices[j][16] == 4 for j in indices[i:i+3]) for j in indices[i:i+3]]
    fitted = fit_thong(selected)
    keep = [i for i, v in enumerate(vertices) if v[16] != 4]
    mapping = {old: new for new, old in enumerate(keep)}
    kept_bytes = b''.join(raw[offset+i*68:offset+(i+1)*68] for i in keep)
    kept_indices = [mapping[j] for i in range(0, len(indices), 3)
                    if all(vertices[j][16] != 4 for j in indices[i:i+3]) for j in indices[i:i+3]]
    new_indices = kept_indices + list(range(len(keep), len(keep)+len(fitted)))
    header = bytearray(raw[:offset])
    struct.pack_into('<III', header, 8, len(joints), len(keep)+len(fitted), len(new_indices))
    payload = bytes(header)+kept_bytes+b''.join(struct.pack('<8f4I4fI', *v) for v in fitted)
    payload += struct.pack('<'+'I'*len(new_indices), *new_indices)
    path.write_bytes(payload)
    _, current, _ = load_mesh(path)
    assert b''.join(struct.pack('<8f4I4fI', *v) for v in current if v[16] != 4) == kept_bytes
    assert payload[20:offset] == raw[20:offset]
    obj = bpy.data.objects[role+'.4']
    mesh = bpy.data.meshes.new(role+'.thong')
    mesh.from_pydata([(v[0]*.01, -v[2]*.01, v[1]*.01) for v in fitted], [],
                     [tuple(range(i, i+3)) for i in range(0, len(fitted), 3)])
    mesh.update()
    uv = mesh.uv_layers.new()
    for loop in mesh.loops:
        uv.data[loop.index].uv = fitted[loop.vertex_index][6:8]
    for material in obj.data.materials:
        mesh.materials.append(material)
    obj.data = mesh
    for group in list(obj.vertex_groups):
        obj.vertex_groups.remove(group)
    for ji, joint in enumerate(joints):
        group = obj.vertex_groups.new(name=joint['name'])
        for vi, v in enumerate(fitted):
            weight = sum(w for j, w in zip(v[8:12], v[12:16]) if j == ji)
            if weight > 0:
                group.add([vi], weight, 'REPLACE')
    entry['after_sha256'] = hashlib.sha256(payload).hexdigest()
    entry['garment_triangles']['4'] = len(fitted)//3
    entry['underpants_shape'] = 'thong: 1cm waist band, triangular front, 2cm rear strip'
    report.append(dict(role=role, before_sha256=hashlib.sha256(raw).hexdigest(),
                       after_sha256=entry['after_sha256'], triangles_before=len(selected)//3,
                       triangles_after=len(fitted)//3, other_vertex_bytes_preserved=True,
                       joints_preserved=True))
manifest['underwear_update'] = '2026-12-03 female thong correction; male/merchant unchanged'
manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE/'thong-wardrobe.blend'))
(SOURCE/'thong-manifest.json').write_text(json.dumps(dict(date='2026-12-03',
    source='wardrobe.blend preserved', edited_source='thong-wardrobe.blend',
    characters=report, game_execution='not performed'), indent=2), encoding='utf-8')
print('THONG_FITTED', json.dumps(report))
