"""Regression checks for road burial and concrete/asphalt depth fighting."""
import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    source = ROOT / 'Assets/ArtSource/Environment/CoastalCity20261211'
    design = json.loads((source / 'city-design.json').read_text(encoding='utf-8-sig'))
    raw = (ROOT / 'Assets/Models/CoastalCity/foothills.bin').read_bytes()
    assert raw[:8] == b'TKSOIL02'
    nx, nz, x0, z0, step = struct.unpack_from('<II3f', raw, 8)
    heights = struct.unpack_from(f'<{nx*nz}f', raw, 28)

    def height(x, z):
        gx, gz = (x-x0)/step, (z-z0)/step
        if not (0 <= gx <= nx-1 and 0 <= gz <= nz-1):
            return None
        ix, iz = min(nx-2, int(gx)), min(nz-2, int(gz))
        u, v = gx-ix, gz-iz
        a, b = heights[iz*nx+ix:iz*nx+ix+2]
        c, d = heights[(iz+1)*nx+ix:(iz+1)*nx+ix+2]
        return a+(b-a)*u+(c-a)*v if u+v <= 1 else d+(c-d)*(1-u)+(b-d)*(1-v)

    probes = 0
    for road in design['roads']:
        width = road['widthMeters']/2 + road.get('sidewalkWidthMeters', 1.5)
        for a, b in zip(road['points'], road['points'][1:]):
            dx, dz = b[0]-a[0], b[2]-a[2]
            length = math.hypot(dx, dz)
            for i in range(math.ceil(length)+1):
                t = min(1, i/length)
                for offset in [-width, 0, width]:
                    x, z = a[0]+dx*t-dz/length*offset, a[2]+dz*t+dx/length*offset
                    h = height(x, z)
                    if h is None:
                        continue
                    assert h < .001, f"Terrain covers {road['id']} at {(x,z,h)}"
                    probes += 1

    mesh = (ROOT / 'Assets/Models/CoastalCity/city.bin').read_bytes()
    groups, = struct.unpack_from('<I', mesh, 8)
    cursor, asphalt, concrete = 12, 0, 0
    for _ in range(groups):
        r, g, b, count = struct.unpack_from('<3fI', mesh, cursor)
        cursor += 16
        color = tuple(round(v*255) for v in (r,g,b))
        for i in range(0, count, 3):
            tri = [struct.unpack_from('<8f', mesh, cursor+(i+j)*32) for j in range(3)]
            if max(abs(v[1]-.025) for v in tri) < .00001:
                assert color != (117,117,107), 'Sidewalk still coplanar with asphalt'
                asphalt += color == (48,51,51)
            if max(abs(v[1]-.012) for v in tri) < .00001:
                concrete += color == (117,117,107)
        cursor += count*32
    assert asphalt and concrete, 'Missing road/sidewalk verification coverage'
    harbour = next(cp for cp in design['checkpoints'] if cp['id'] == 'CP7')
    angle = math.radians(harbour['yaw'])
    cosine, sine = math.cos(angle), math.sin(angle)
    harbourQuayTop = 0.025
    quayVertices = 0
    cursor = 12
    for _ in range(groups):
        r, g, b, count = struct.unpack_from('<3fI', mesh, cursor)
        cursor += 16
        color = tuple(round(v*255) for v in (r,g,b))
        for i in range(count):
            x, y, z = struct.unpack_from('<3f', mesh, cursor+i*32)
            dx, dz = x-harbour['position'][0], z-harbour['position'][2]
            u = dx*cosine-dz*sine
            v = dx*sine+dz*cosine
            if color == (117,117,107) and abs(u) < 18 and 0 < v < 32:
                if y >= harbourQuayTop-.001:
                    quayVertices += 1
        cursor += count*32
    assert quayVertices, 'Missing separated harbour quay surface'
    report = dict(passed=True, roadShoulderProbes=probes, asphaltTriangles=asphalt,
                  loweredSidewalkTriangles=concrete, harbourQuayVertices=quayVertices,
                  harbourQuayMinimumHeight=harbourQuayTop, roadCount=len(design['roads']))
    out = ROOT / '.build/coastal-city-20261211/surface-validation.json'
    out.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
