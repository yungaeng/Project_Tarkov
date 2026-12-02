"""Shared geometric thong cut for existing fitted garment triangles (cm units)."""
import math

def interpolate(a, b, t):
    out = [a[i] + (b[i]-a[i])*t for i in range(8)]
    weights = {}
    for v, factor in ((a, 1-t), (b, t)):
        for joint, weight in zip(v[8:12], v[12:16]):
            weights[joint] = weights.get(joint, 0) + weight*factor
    pairs = sorted(weights.items(), key=lambda pair: -pair[1])[:4]
    total = sum(w for _, w in pairs)
    return out + [j for j, _ in pairs] + [0]*(4-len(pairs)) + [w/total for _, w in pairs] + [0.]*(4-len(pairs)) + [4]

def clip(poly, distance):
    result = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        da, db = distance(a), distance(b)
        if da >= 0:
            result.append(a)
        if (da >= 0) != (db >= 0):
            result.append(interpolate(a, b, da/(da-db)))
    return result

def fit_thong(records):
    result = []
    # Disjoint waist band, triangular front and narrow rear strip.
    cuts = [
        [lambda v: v[1]-104.0],
        [lambda v: 104.0-v[1], lambda v: v[2]+3.0,
         lambda v: 1.3+(v[1]-89.0)*.48-v[0],
         lambda v: 1.3+(v[1]-89.0)*.48+v[0]],
        [lambda v: 104.0-v[1], lambda v: -3.0-v[2],
         lambda v: 1.0-v[0], lambda v: 1.0+v[0]],
    ]
    for start in range(0, len(records), 3):
        for planes in cuts:
            poly = [list(v) for v in records[start:start+3]]
            for plane in planes:
                poly = clip(poly, plane) if poly else []
            for i in range(1, len(poly)-1):
                tri = [poly[0][:], poly[i][:], poly[i+1][:]]
                a = [tri[1][j]-tri[0][j] for j in range(3)]
                b = [tri[2][j]-tri[0][j] for j in range(3)]
                n = [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
                length = math.sqrt(sum(x*x for x in n))
                if length < 1e-5:
                    continue
                for v in tri:
                    v[3:6] = [x/length for x in n]
                    result.append(v)
    return result
