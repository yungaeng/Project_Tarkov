"""Fit the isolated hairstyle using swept, ridged leaf-shaped polygon volumes."""
import bpy, bmesh, math, os
from mathutils import Vector
OUT=r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\FacilitiesEngineer\HairStudy'
scene=bpy.context.scene;col=bpy.data.collections['04_HAIR_LOW_POLY'];used=set()

def material(name,color):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    n=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');n.inputs['Base Color'].default_value=(*color,1);n.inputs['Roughness'].default_value=.78
    return m

mats=[material('Hair study chestnut %d'%i,c) for i,c in enumerate([(.15,.075,.050),(.18,.095,.067),(.205,.12,.089),(.13,.065,.045)])]

def mesh(name,verts,faces):
    me=bpy.data.meshes.new(name+' study mesh');me.from_pydata(verts,[],faces);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
    # Interior of the rear hair shell is open, as on the scalp cap. Cull the
    # inward-facing panels above the neck opening, retaining the exterior form.
    if name.startswith(('Hair rear long lock','Hair crown diagonal layer')):
        bm=bmesh.new();bm.from_mesh(me)
        inner=[]
        for f in bm.faces:
            c=f.calc_center_median();opening=.085
            if f.normal.y<-.10 and abs(c.x)<opening and c.z>1.16:inner.append(f)
        bmesh.ops.delete(bm,geom=inner,context='FACES_ONLY');bm.to_mesh(me);bm.free()
    ob=bpy.data.objects.get(name)
    if not ob:ob=bpy.data.objects.new(name,me);col.objects.link(ob)
    else:ob.data=me
    for m in mats:me.materials.append(m)
    for p in me.polygons:p.material_index=(p.index*7+len(name))%4
    ob.hide_set(False);ob.hide_render=False;used.add(name)
    return ob

def strand(name,points,widths,depths):
    pts=[Vector(p) for p in points]
    if name.startswith('Hair side cascade 1'):
        for p in pts:p.z-=.023*math.exp(-((p.z-1.30)/.20)**2)
    if len(pts)>=5:
        ps=[];ws=[];ds=[]
        for j in range(len(pts)-1):
            p0=pts[max(0,j-1)];p1=pts[j];p2=pts[j+1];p3=pts[min(len(pts)-1,j+2)]
            for t in [0,.5]:
                ps.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t*t*t))
                ws.append(widths[j]*(1-t)+widths[j+1]*t);ds.append(depths[j]*(1-t)+depths[j+1]*t)
        pts=ps+[pts[-1]];widths=ws+[widths[-1]];depths=ds+[depths[-1]]
    # Facet rings follow the flow instead of forming horizontal stepped shelves.
    vs=[];N=6
    for j,p in enumerate(pts):
        tangent=(pts[min(j+1,len(pts)-1)]-pts[max(0,j-1)]).normalized()
        width=Vector((-tangent.z,0,tangent.x)).normalized();depth=tangent.cross(width).normalized()
        for i in range(N):
            angle=2*math.pi*i/N
            vs.append(p+width*(widths[j]*math.cos(angle))+depth*(depths[j]*math.sin(angle)))
    fs=[tuple(reversed(range(N)))]
    for j in range(len(pts)-1):
        for i in range(N):
            a=j*N+i;b=j*N+(i+1)%N;c=(j+1)*N+(i+1)%N;d=(j+1)*N+i
            if (i+j)%3==0:fs.extend([(a,b,c),(a,c,d)])
            else:fs.append((a,b,c,d))
    fs.append(tuple((len(pts)-1)*N+i for i in range(N)))
    return mesh(name,vs,fs)

# The broad rounded crown uses large irregular polygon facets.
vs=[];fs=[];N=16;R=6
for j in range(R):
    for i in range(N):
        phi=2*math.pi*i/N;front=max(0,-math.sin(phi));back=max(0,math.sin(phi))
        limit=1.68-.33*front+.92*back;theta=.025+(limit-.025)*j/(R-1)
        vs.append((.146*math.sin(theta)*math.cos(phi),.005+.117*math.sin(theta)*math.sin(phi),1.455+.145*math.cos(theta)))
for j in range(R-1):
    for i in range(N):
        a=j*N+i;b=j*N+(i+1)%N;c=(j+1)*N+(i+1)%N;d=(j+1)*N+i
        if (j+i)%2:fs.extend([(a,b,c),(a,c,d)])
        else:fs.extend([(a,b,d),(b,c,d)])
fs.append(tuple(reversed(range(N))));mesh('Hair scalp - fitted faceted cap',vs,fs)

# Asymmetric pointed fringe from the single crown part.
fringes=[
 ([(.0,-.043,1.588),(-.036,-.101,1.55),(-.070,-.122,1.492),(-.112,-.112,1.429)],[.014,.037,.031,.001]),
 ([(.012,-.047,1.588),(.041,-.103,1.552),(.080,-.122,1.477),(.126,-.093,1.424)],[.013,.035,.032,.001]),
 ([(-.004,-.069,1.574),(.008,-.129,1.523),(.021,-.143,1.466),(.034,-.136,1.415)],[.016,.025,.020,.001]),
 ([(-.022,-.061,1.569),(-.042,-.125,1.511),(-.051,-.137,1.454),(-.071,-.126,1.417)],[.014,.022,.017,.001]),
 ([(.076,-.030,1.554),(.105,-.078,1.492),(.120,-.102,1.418),(.092,-.118,1.352)],[.014,.025,.022,.001]),
 ([(-.078,-.025,1.553),(-.109,-.074,1.478),(-.121,-.096,1.416),(-.095,-.113,1.342)],[.015,.026,.021,.001])]
for i,(p,w) in enumerate(fringes):strand('Hair fringe %d'%i,p,w,[.011,.018,.016,.001])

# Side contours, deliberately staggered rather than identical zigzag repetitions.
for sign in [-1,1]:
    shift=.012 if sign==1 else 0
    strand('Hair side cascade %d 0'%sign,[(sign*.100,-.019,1.522),(sign*.137,-.010,1.425),(sign*.115,.055,1.354),(sign*.167,.100,1.280),(sign*.129,.110,1.201),(sign*.165,.130,1.116),(sign*.126,.140,1.070+shift)], [.018,.025,.022,.030,.028,.023,.001],[.015,.023,.021,.025,.025,.018,.001])
    strand('Hair side cascade %d 1'%sign,[(sign*.091,.028,1.533),(sign*.144,.055,1.429),(sign*.122,.080,1.350),(sign*.172,.110,1.243),(sign*.132,.095,1.159),(sign*.164,.120,1.058),(sign*.139,.130,1.015+shift)], [.021,.031,.028,.031,.029,.025,.001],[.019,.025,.026,.026,.026,.019,.001])
    strand('Hair side cascade %d 2'%sign,[(sign*.075,.069,1.532),(sign*.122,.100,1.418),(sign*.140,.090,1.332),(sign*.111,.130,1.236),(sign*.143,.113,1.121),(sign*.109,.135,1.022),(sign*.104,.125,.977+shift)], [.022,.033,.028,.033,.029,.023,.001],[.020,.026,.024,.029,.026,.020,.001])

# Large diagonal shells over the back of the crown; tips converge into an overlapping V.
for sign in [-1,1]:
    strand('Hair crown diagonal layer %d 0'%sign,[(sign*.019,.045,1.581),(sign*.085,.104,1.520),(sign*.105,.144,1.430),(sign*.067,.165,1.364),(sign*.006,.164,1.333)], [.016,.040,.041,.030,.001],[.012,.022,.026,.022,.001])
    strand('Hair crown diagonal layer %d 1'%sign,[(sign*.096,.078,1.466),(sign*.112,.128,1.406),(sign*.077,.173,1.345),(-sign*.021,.184,1.298)], [.018,.026,.030,.001],[.013,.020,.022,.001])

# Back locks alternate diagonal overlaps and terminate at different heights.
rear=[
 ([(-.086,.109,1.386),(-.111,.134,1.292),(-.071,.170,1.200),(-.103,.157,1.093),(-.066,.173,.995)],[.027,.041,.037,.029,.001]),
 ([(.083,.111,1.387),(.103,.151,1.282),(.061,.182,1.183),(.104,.156,1.078),(.073,.173,.956)],[.029,.038,.035,.030,.001]),
 ([(-.038,.125,1.350),(-.021,.175,1.250),(.037,.194,1.146),(.009,.188,1.036),(.022,.183,.916)],[.026,.038,.040,.028,.001]),
 ([(.032,.130,1.345),(.061,.155,1.243),(.012,.174,1.140),(-.034,.169,1.025),(-.020,.151,.948)],[.024,.032,.037,.028,.001]),
 ([(-.111,.079,1.317),(-.151,.111,1.208),(-.110,.139,1.110),(-.139,.114,1.007),(-.113,.126,.962)],[.024,.032,.031,.025,.001]),
 ([(.113,.080,1.307),(.147,.120,1.215),(.107,.144,1.115),(.142,.123,1.020),(.103,.129,.973)],[.025,.033,.032,.025,.001]),
 ([(.004,.090,1.337),(-.036,.128,1.207),(.016,.145,1.082),(-.009,.130,.971)],[.029,.038,.035,.001]),
 ([(-.053,.071,1.333),(-.085,.110,1.197),(-.041,.132,1.076),(-.069,.117,.981)],[.027,.033,.030,.001]),
 ([(.059,.072,1.330),(.088,.112,1.203),(.046,.132,1.093),(.068,.117,.998)],[.027,.034,.030,.001])]
for i,(p,w) in enumerate(rear):strand('Hair rear long lock %02d'%i,p,w,[.018]+[.028]*(len(p)-2)+[.001])
strand('Hair ahoge',[(.009,-.006,1.593),(.018,.015,1.627),(.008,.035,1.650),(-.025,.060,1.661),(-.061,.085,1.654),(-.091,.100,1.633),(-.112,.110,1.616)],[.007,.010,.009,.008,.006,.003,.0005],[.005,.006,.006,.005,.004,.002,.0005])

for o in scene.objects:
    if o.type=='MESH':o.hide_set(o.name not in used);o.hide_render=o.name not in used;o.select_set(o.name in used)
for name in used:
    for v in bpy.data.objects[name].data.vertices:v.co.x*=.90
scene.camera.data.ortho_scale=.79;scene.camera.location=(0,-4,1.287);scene.camera.rotation_euler=(Vector((0,.025,1.287))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=800;scene.render.resolution_y=1000;scene.world.color=(.8,.8,.8);scene.display.shading.show_shadows=False;scene.display.shading.show_cavity=False;scene.display.shading.show_backface_culling=True
scene['hair_reference']=os.path.join(OUT,'hair-only-reference.png')
bpy.context.view_layer.objects.active=bpy.data.objects['Hair scalp - fitted faceted cap']
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'engineer-hair-study-v2.blend'))
print('Isolated hair fit saved, original body hidden and preserved.')
