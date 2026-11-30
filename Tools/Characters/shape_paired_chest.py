"""Shape two softly separated chest volumes on the existing neutral mannequin."""
import bpy,bmesh,math
from mathutils import Vector
b=bpy.data.objects['Engineer_BaseBody_A']
def smooth(t):
    t=max(0,min(1,t));return t*t*(3-2*t)
if not b.data.get('paired_chest_resolution'):
    bm=bmesh.new();bm.from_mesh(b.data)
    edges=[e for e in bm.edges if all(1.075<v.co.z<1.25 and v.co.y<-.035 and abs(v.co.x)<.13 for v in e.verts)]
    bmesh.ops.subdivide_edges(bm,edges=edges,cuts=1,use_grid_fill=True)
    bm.to_mesh(b.data);bm.free();b.data['paired_chest_resolution']=True
for v in b.data.vertices:
    x,y,z=v.co
    weight=smooth((z-1.00)/.055)*(1-smooth((z-1.245)/.055))*smooth((-y-.040)/.040)*(1-smooth((abs(x)-.096)/.034))
    if weight>0:
        rib=-.100*math.sqrt(max(.10,1-(x/.155)**2))
        volume=sum(.034*math.exp(-1.20*(((x-c)/.040)**2+((z-1.165)/.064)**2)) for c in [-.052,.052])
        v.co.y=y*(1-weight)+(rib-volume)*weight
neighbors={v.index:[] for v in b.data.vertices}
for e in b.data.edges:
    a,c=e.vertices;neighbors[a].append(c);neighbors[c].append(a)
for _ in range(3):
    coords=[v.co.copy() for v in b.data.vertices]
    for v in b.data.vertices:
        x,y,z=coords[v.index];w=.24*math.exp(-((z-1.16)/.085)**2)*smooth((-y-.03)/.05)
        if 1.04<z<1.28 and abs(x)<.13 and w>.01:
            avg=sum((coords[i] for i in neighbors[v.index]),Vector())/len(neighbors[v.index]);v.co=coords[v.index].lerp(avg,w)
for p in b.data.polygons:p.use_smooth=True
b.data.update();b['chest_shape']='Paired gently separated rounded volumes, soft upper root and sternum transition; featureless mannequin surface.'
print('Paired natural chest volumes shaped.')
