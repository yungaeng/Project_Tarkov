"""Asymmetric leaf-shaped front locks, with the part offset toward the reference side."""
import bpy,bmesh,math
from mathutils import Vector
col=bpy.data.collections['04_HAIR_LOW_POLY'];m=bpy.data.materials['Hair study chestnut 1']
def leaf(name,points,widths,depths):
    pts=[Vector(p) for p in points];vs=[];N=4
    for j,p in enumerate(pts):
        t=(pts[min(j+1,len(pts)-1)]-pts[max(0,j-1)]).normalized();w=Vector((-t.z,0,t.x)).normalized();d=t.cross(w).normalized()
        for i in range(N):
            a=2*math.pi*i/N;vs.append(p+w*widths[j]*math.cos(a)+d*depths[j]*math.sin(a))
    fs=[tuple(reversed(range(N)))]
    for j in range(len(pts)-1):
        for i in range(N):fs.append((j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i))
    fs.append(tuple((len(pts)-1)*N+i for i in range(N)))
    me=bpy.data.meshes.new(name+' reference leaf');me.from_pydata(vs,[],fs);me.update();bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free();me.materials.append(m)
    ob=bpy.data.objects.get(name)
    if ob:ob.data=me
    else:ob=bpy.data.objects.new(name,me);col.objects.link(ob)
    ob.hide_set(False);ob.hide_render=False

leaves=[
 ([(0,-.040,1.580),(-.025,-.100,1.550),(-.065,-.135,1.505),(-.095,-.120,1.460),(-.138,-.100,1.430)],[.010,.033,.028,.020,.001],[.007,.017,.017,.012,.001]),
 ([(.006,-.025,1.580),(.040,-.100,1.550),(.070,-.130,1.505),(.095,-.120,1.460),(.140,-.100,1.420)],[.010,.031,.029,.019,.001],[.007,.016,.016,.012,.001]),
 ([(-.005,-.060,1.575),(-.010,-.125,1.530),(-.003,-.145,1.480),(.012,-.145,1.438)],[.015,.030,.022,.001],[.009,.017,.014,.001]),
 ([(-.020,-.080,1.559),(-.045,-.125,1.515),(-.075,-.135,1.480),(-.102,-.120,1.445)],[.010,.015,.010,.001],[.007,.011,.008,.001]),
 ([(.080,-.040,1.547),(.115,-.064,1.484),(.120,-.040,1.421),(.103,.012,1.362),(.090,.050,1.330)],[.010,.025,.023,.012,.001],[.007,.017,.017,.010,.001]),
 ([(-.075,-.045,1.540),(-.112,-.070,1.480),(-.117,-.040,1.416),(-.099,.015,1.361),(-.089,.052,1.335)],[.010,.025,.022,.012,.001],[.007,.017,.016,.010,.001])]
for i,(p,w,d) in enumerate(leaves):leaf('Hair fringe %d'%i,p,w,d)
extra=bpy.data.objects.get('Hair fringe layered right')
if extra:extra.hide_set(True);extra.hide_render=True
for sign in [-1,1]:
    leaf('Hair inner nape '+str(sign),[(sign*.092,.040,1.460),(sign*.095,.065,1.360),(sign*.075,.080,1.270),(sign*.100,.085,1.200)],[.023,.033,.029,.001],[.014,.020,.018,.001])
print('Asymmetric diagonal fringe and ear-framing leaves reshaped.')
