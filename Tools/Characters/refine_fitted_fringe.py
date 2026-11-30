"""Fit the reference's pointed fringe and broad diagonal temple sweeps to the face."""
import bpy,bmesh,math,os
from mathutils import Vector
col=bpy.data.collections['04_HAIR_LOW_POLY']
mats=[bpy.data.materials['Hair study chestnut %d'%i] for i in range(4)]
# Facet contrast comes from the actual planes, avoiding a checkerboard of colors.
for mat in mats:
    mat.diffuse_color=(.18,.095,.067,1)
    n=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED');n.inputs['Base Color'].default_value=(.18,.095,.067,1)

def loft(name,points,widths,depths,mode='front'):
    pts=[Vector(p) for p in points];vs=[];N=6
    for j,p in enumerate(pts):
        tangent=(pts[min(len(pts)-1,j+1)]-pts[max(0,j-1)]).normalized()
        w=Vector((-tangent.z,0,tangent.x)) if mode=='front' else Vector((0,-tangent.z,tangent.y))
        w.normalize();d=tangent.cross(w).normalized()
        for i in range(N):
            a=2*math.pi*i/N;vs.append(p+w*(widths[j]*math.cos(a))+d*(depths[j]*math.sin(a)))
    fs=[tuple(reversed(range(N)))]
    for j in range(len(pts)-1):
        for i in range(N):
            a=j*N+i;b=j*N+(i+1)%N;c=(j+1)*N+(i+1)%N;d=(j+1)*N+i
            fs.extend([(a,b,c),(a,c,d)]) if (i+j)%3==0 else fs.append((a,b,c,d))
    fs.append(tuple((len(pts)-1)*N+i for i in range(N)))
    me=bpy.data.meshes.new(name+' fitted');me.from_pydata(vs,[],fs);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
    ob=bpy.data.objects.get(name)
    if ob:ob.data=me
    else:ob=bpy.data.objects.new(name,me);col.objects.link(ob)
    for m in mats:me.materials.append(m)
    for p in me.polygons:p.material_index=(p.index*3)%4
    ob.hide_set(False);ob.hide_render=False
    return ob

# A diagonal central point stops above the eye opening; side fringe frames the cheek.
loft('Hair fringe 0',[(0,-.043,1.575),(-.0324,-.101,1.550),(-.063,-.122,1.492),(-.1008,-.112,1.429)],[.0126,.0333,.0279,.001],[.011,.018,.016,.001])
loft('Hair fringe 1',[(.0108,-.047,1.575),(.0369,-.103,1.552),(.072,-.122,1.477),(.1134,-.093,1.424)],[.012,.0315,.0288,.001],[.011,.018,.016,.001])
loft('Hair fringe 2',[(-.004,-.065,1.574),(.003,-.123,1.531),(.011,-.140,1.492),(.005,-.140,1.460)],[.012,.023,.017,.001],[.008,.015,.012,.001])
loft('Hair fringe 3',[(-.021,-.061,1.569),(-.042,-.119,1.520),(-.067,-.135,1.470),(-.087,-.119,1.417)],[.011,.020,.015,.001],[.008,.014,.012,.001])
loft('Hair fringe 4',[(.0684,-.030,1.554),(.0945,-.078,1.492),(.108,-.102,1.418),(.0828,-.080,1.390)],[.0126,.0225,.0198,.001],[.011,.018,.016,.001])
loft('Hair fringe 5',[(-.0702,-.025,1.553),(-.0981,-.074,1.478),(-.1089,-.096,1.416),(-.0855,-.075,1.384)],[.0135,.0234,.0189,.001],[.011,.018,.016,.001])
for sign in [-1,1]:
    # Broad flattened leaf-shaped volume spanning the side of the crown.
    loft('Hair temple sweep '+str(sign),[(sign*.038,-.027,1.581),(sign*.085,-.061,1.550),(sign*.119,-.051,1.500),(sign*.130,-.006,1.450),(sign*.112,.057,1.404),(sign*.080,.112,1.376)], [.009,.029,.039,.040,.031,.001],[.007,.017,.020,.019,.015,.001],mode='side')
print('Front eye clearance and broad side sweeps updated.')

# The open iris discs must face the camera when hair backface culling is active.
for ob in bpy.context.scene.objects:
    if ob.type=='MESH' and ob.name.startswith('Iris'):
        bm=bmesh.new();bm.from_mesh(ob.data)
        for f in bm.faces:
            if f.normal.y>0:f.normal_flip()
        bm.to_mesh(ob.data);bm.free();ob.data.update()
