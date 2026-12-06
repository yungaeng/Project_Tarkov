"""Resolve actual hair triangle/head crossings while retaining independent parts."""
import bpy,bmesh,numpy as np,json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Hair')
head=bpy.data.objects['Medic.Head'];hair=bpy.data.objects['Medic.Hair']
tree=BVHTree.FromPolygons([v.co[:] for v in head.data.vertices],[p.vertices[:] for p in head.data.polygons])
bm=bmesh.new();bm.from_mesh(hair.data);bm.verts.ensure_lookup_table();bm.verts.index_update();pending=set(bm.verts);axes={}
while pending:
    todo=[pending.pop()];group=[]
    while todo:
        v=todo.pop();group.append(v)
        for e in v.link_edges:
            w=e.other_vert(v)
            if w in pending:pending.remove(w);todo.append(w)
    c=np.mean([v.co[:] for v in group],axis=0);axis=0 if abs(c[0])>abs(c[1]-.025) else 1;sign=1 if c[axis]>(0 if axis==0 else .025) else -1
    for v in group:axes[v.index]=(axis,sign)
bm.free();initial=np.array([v.co[:] for v in hair.data.vertices])
def inside(p):
    direction=Vector((.913,.371,.183)).normalized();q=p.copy();count=0
    for j in range(30):
        hit=tree.ray_cast(q,direction,4)[0]
        if hit is None:break
        count+=1;q=hit+direction*.00001
    return count%2==1
def clearance(p,axis,sign):
    origin=p.copy();origin[axis]=sign*2;d=Vector((0,0,0));d[axis]=-sign
    h=tree.ray_cast(origin,d,4)[0]
    return max(0,sign*(h[axis]+sign*.0012-p[axis])) if h is not None else 0
def crossed(t):
    pts=[hair.data.vertices[i].co for i in t.vertices]
    for a,b in zip(pts,pts[1:]+pts[:1]):
        d=b-a;length=d.length
        if length>.00003 and tree.ray_cast(a+d.normalized()*.00001,d.normalized(),length-.00002)[0] is not None:return True
    return False
before=None
for iteration in range(8):
    hair.data.calc_loop_triangles();cross=[t for t in hair.data.loop_triangles if crossed(t)]
    iv=[v.index for v in hair.data.vertices if inside(v.co)]
    if before is None:before={'crossed_triangles':len(cross),'inside_vertices':len(iv)}
    if not cross and not iv:break
    correction=np.zeros(len(hair.data.vertices))
    for idx in iv:
        axis,sign=axes[idx];correction[idx]=clearance(hair.data.vertices[idx].co,axis,sign)
    for t in cross:
        ids=list(t.vertices);pts=[hair.data.vertices[i].co for i in ids];axis,sign=axes[ids[0]]
        longest=max((a-b).length for a,b in zip(pts,pts[1:]+pts[:1]));steps=max(3,min(32,int(longest/.003)+1));need=0
        for i in range(steps+1):
            for j in range(steps+1-i):
                a=i/steps;b=j/steps;p=pts[0]*a+pts[1]*b+pts[2]*(1-a-b)
                need=max(need,clearance(p,axis,sign))
        for idx in ids:correction[idx]=max(correction[idx],need)
    for idx,need in enumerate(correction):
        if need<.00001:continue
        axis,sign=axes[idx];v=hair.data.vertices[idx]
        used=abs(v.co[axis]-initial[idx,axis]);v.co[axis]+=sign*min(need,max(0,.014-used))
    hair.data.update()
hair.data.calc_loop_triangles();cross=[t for t in hair.data.loop_triangles if crossed(t)];iv=[v.index for v in hair.data.vertices if inside(v.co)]
report={'before':before,'after':{'crossed_triangles':len(cross),'inside_vertices':len(iv)},
    'max_additional_depth_adjustment_mm':max((v.co-Vector(initial[v.index])).length for v in hair.data.vertices)*1000,
    'head_body_hair_remain_separate':True}
(OUT/'final-scalp-intersection-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-separated-parts.blend'))
print('ACTUAL_SCALP_INTERSECTION_CHECK',json.dumps(report))
