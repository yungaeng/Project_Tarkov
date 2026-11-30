"""Verify restored apartment meshes/materials and packaged runtime copies."""
from pathlib import Path
import hashlib
import json
import math
import struct

root = Path(__file__).resolve().parents[2]
source = root / 'Assets/Models/Hideout'
packaged = root / 'Project_Tarkov/x64/Debug/Assets/Models/Hideout'
record = json.loads((source / 'export.json').read_text(encoding='utf-8'))
errors = []
triangles = 0
texture_bytes = 0
for name, expected in record['files'].items():
    path = source / name
    data = path.read_bytes()
    matches = hashlib.sha256(data).hexdigest() == expected
    if not matches and path.suffix == '.txt':
        # The original Windows export hashed CRLF; Git stores LF manifests.
        canonical = data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        matches = hashlib.sha256(canonical).hexdigest() == expected
    if not matches:
        errors.append(f'Export hash differs: {name}')
    target = packaged / name
    if not target.is_file() or target.read_bytes() != data:
        errors.append(f'Packaged copy differs: {name}')
for part in record['parts']:
    data = (source / part['file']).read_bytes()
    vertices, indices = struct.unpack_from('<II', data)
    assert vertices and indices and len(data) == 8 + vertices * 32 + indices * 4 and indices % 3 == 0
    for vertex in struct.iter_unpack('<8f', data[8:8 + vertices * 32]):
        assert all(map(math.isfinite, vertex))
        assert abs(sum(v * v for v in vertex[3:6]) - 1) <= .02
    assert max(struct.unpack_from(f'<{indices}I', data, 8 + vertices * 32)) < vertices
    triangles += indices // 3 * (4 if part['class'] in (1, 2) else 1)
for name, material in record['materials'].items():
    for channel, resolution in material['resolutions'].items():
        image = (source / name / (channel + '.png')).read_bytes()
        width, height = struct.unpack_from('>II', image, 16)
        assert (width, height) == (resolution, resolution)
        texture_bytes += int(width * height * 4 * 4 / 3)
assert triangles <= 400000 and texture_bytes <= 64000000
report = {'status': 'passed' if not errors else 'failed', 'errors': errors,
          'verified_files': len(record['files']), 'full_apartment_triangles': triangles,
          'material_gpu_bytes_with_mipmaps': texture_bytes, 'export_source_sha256': record['sourceSha256']}
output = root / '.build/apartment-merge-20261130/asset-audit.json'
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
raise SystemExit(bool(errors))
