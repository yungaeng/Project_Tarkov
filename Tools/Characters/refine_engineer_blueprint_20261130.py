"""Reference-driven face and hair redesign, authorized after the first likeness review."""
import bpy, math, os
from mathutils import Vector
ROOT=r'F:\Git Repository\Project_Tarkov'
OUT=os.path.join(ROOT,'Assets/ArtSource/Characters/FacilitiesEngineer/Animated')
scene=bpy.context.scene
old=bpy.data.collections.new('97_PREVIOUS_HAIR_DESIGN_HIDDEN');scene.collection.children.link(old)
for o in list(scene.objects):
    if o.name.startswith('Hair '):
        for c in list(o.users_collection):c.objects.unlink(o)
        old.objects.link(o);o.hide_render=True;o.hide_set(True)
old.hide_render=True;old.hide_viewport=True
haircol=bpy.data.collections.new('24_BLUEPRINT_HAIR');scene.collection.children.link(haircol)

def material(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value=(*color,1);p.inputs['Roughness'].default_value=.83
    return m
hairmats=[material('Blueprint hair brown '+str(i),c) for i,c in enumerate([(.17,.085,.058),(.205,.11,.078),(.145,.068,.046),(.185,.097,.067)])]

def mesh(name,vs,fs):
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
    ob=bpy.data.objects.new(name,me);haircol.objects.link(ob)
    for m in hairmats:me.materials.append(m)
    for p in me.polygons:p.material_index=(p.index*7+len(name))%4
    return ob

def lock(name,points,widths,depths):
    # Six-sided solid sculpted locks with sharp, closed ends.
    vs=[];n=6
    for j,pt in enumerate(points):
        p=Vector(pt);d=(Vector(points[min(j+1,len(points)-1)])-Vector(points[max(j-1,0)])).normalized()
        u=Vector((1,0,0));u=(u-d*u.dot(d)).normalized();v=d.cross(u).normalized()
        for i in range(n):
            a=2*math.pi*i/n;vs.append(p+u*widths[j]*math.cos(a)+v*depths[j]*math.sin(a))
    fs=[]
    for j in range(len(points)-1):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;c=(j+1)*n+(i+1)%n;d=(j+1)*n+i
            if (j+i)%3==0:fs.extend([(a,b,c),(a,c,d)])
            else:fs.append((a,b,c,d))
    fs.extend([tuple(reversed(range(n))),tuple((len(points)-1)*n+i for i in range(n))])
    ob=mesh(name,vs,fs);ob['hair_deformation']='chain' if len(points)>4 else 'head'
    ob['centerline']=[list(p) for p in points]
    return ob

# Skull-fitting cap; a high front hairline is concealed by layered fringe.
N=20;R=7;vs=[]
for j in range(R):
    f=j/(R-1)
    for i in range(N):
        t=2*math.pi*i/N
        # Front has a shorter cap; side/back extend behind temple locks.
        front=max(0,-math.sin(t));phi=.035+f*(1.85-.63*front)
        vs.append((.132*math.sin(phi)*math.cos(t),.006+.111*math.sin(phi)*math.sin(t),1.479+.139*math.cos(phi)))
fs=[]
for j in range(R-1):
    for i in range(N):
        a=j*N+i;b=j*N+(i+1)%N;c=(j+1)*N+(i+1)%N;d=(j+1)*N+i
        fs.extend([(a,b,c),(a,c,d)])
fs.append(tuple(reversed(range(N))))
mesh('BP_Hair_Scalp',vs,fs)

# Deliberately uneven fringe: broad roots, curved ridges, pointed tips.
fringes=[
('Center',[(-.012,-.02,1.617),(-.016,-.091,1.584),(-.012,-.127,1.54),(.012,-.133,1.477)],[.014,.035,.026,.0008]),
('LeftInner',[(.002,-.015,1.617),(.034,-.091,1.579),(.06,-.119,1.536),(.073,-.126,1.484)],[.013,.036,.029,.0008]),
('RightInner',[(-.025,-.018,1.611),(-.055,-.08,1.575),(-.07,-.114,1.542),(-.083,-.129,1.508)],[.016,.034,.027,.0008]),
('LeftSweep',[(.035,-.008,1.61),(.082,-.058,1.577),(.109,-.098,1.522),(.143,-.082,1.473)],[.02,.038,.031,.0008]),
('RightSweep',[(-.043,-.004,1.608),(-.088,-.063,1.572),(-.117,-.103,1.516),(-.146,-.087,1.466)],[.022,.04,.032,.0008]),
('RightSmall',[(-.06,-.007,1.599),(-.104,-.048,1.563),(-.131,-.07,1.53),(-.15,-.075,1.508)],[.018,.024,.019,.0008])]
for name,pts,ws in fringes:lock('BP_Fringe_'+name,pts,ws,[.012,.022,.02,.0008])
for s in [-1,1]:
    lock('BP_Temple_'+str(s),[(s*.105,-.029,1.539),(s*.127,-.066,1.487),(s*.116,-.088,1.426),(s*.139,-.066,1.379),(s*.116,-.077,1.343)], [.027,.031,.025,.022,.0008],[.022,.024,.019,.014,.0008])
    paths=[
    ([(.108,.022,1.515),(.148,.027,1.426),(.126,.033,1.363),(.171,.02,1.297),(.143,.024,1.23),(.187,.008,1.161),(.151,.001,1.09),(.17,-.01,1.039)], [.031,.033,.037,.035,.033,.028,.019,.0008]),
    ([(.103,.065,1.47),(.134,.081,1.39),(.155,.075,1.324),(.133,.068,1.249),(.173,.05,1.18),(.148,.046,1.106),(.12,.025,1.025),(.127,.015,.97)],[.034,.038,.039,.035,.038,.027,.019,.0008]),
    ([(.091,.091,1.442),(.115,.112,1.366),(.126,.106,1.286),(.105,.1,1.219),(.14,.085,1.143),(.118,.08,1.074),(.083,.059,.989)],[.035,.039,.038,.039,.032,.024,.0008])]
    for j,(pts,ws) in enumerate(paths):
        lock('BP_SideCurl_'+str(s)+'_'+str(j),[(s*x,y,z) for x,y,z in pts],ws,[min(.031,w*.75) for w in ws])

# Rear locks overlap like the reference's broad cascading layers.
for j in range(7):
    x=(j-3)*.029;phase=(-1 if j%2 else 1)
    pts=[(x*.5,.076,1.54),(x,.112,1.46),(x+phase*.016,.134,1.376),(x-phase*.015,.141,1.292),(x+phase*.022,.129,1.209),(x-phase*.012,.119,1.12),(x+phase*.01,.097,1.035+abs(j-3)*.009),(x-phase*.014,.075,.947+abs(j-3)*.022)]
    ws=[.029,.037,.043,.044,.038,.031,.023,.0008]
    lock('BP_BackCurl_'+str(j),pts,ws,[min(.035,w*.85) for w in ws])
lock('BP_Ahoge',[(.012,.001,1.61),(.015,.003,1.669),(-.015,.004,1.69),(-.061,.004,1.684),(-.103,.006,1.65)],[.008,.012,.013,.01,.0005],[.007,.009,.009,.006,.0005])

# Open the eye sockets vertically and shorten the lower face locally.
b=bpy.data.objects['Engineer_BaseBody_A'];mw=b.matrix_world;inv=mw.inverted()
for v in b.data.vertices:
    p=mw@v.co
    if p.z>1.34 and p.y<-.067:
        for s in [-1,1]:
            cx=s*.044;dz=p.z-1.467;dx=p.x-cx
            r=((dx/.06)**2+(dz/.06)**2)**.5
            w=max(0,min(1,(1.1-r)/.42))
            if abs(dx)<.061 and abs(dz)<.06:
                p.z+=dz*.43*w;p.x+=dx*(-.045)*w
        # Close the inherited open mouth, reduce its width, soften nose projection.
        if abs(p.x)<.027 and 1.373<p.z<1.405:
            w=max(0,1-abs(p.x)/.027)*max(0,1-abs(p.z-1.389)/.016)
            p.z+=(1.389-p.z)*.78*w
            p.y+=.002*w
        if abs(p.x)<.024 and 1.412<p.z<1.452:
            w=max(0,1-abs(p.x)/.024)*max(0,1-abs(p.z-1.432)/.02)
            p.y+=.004*w
        # Shorter chin-to-mouth spacing, without changing the neck or upper skull.
        if p.z<1.43:p.z+=.010*max(0,1-abs(p.z-1.374)/.055)
    v.co=inv@p
b.data.materials[1]=b.data.materials[0]
sk=b.data.materials[0]
next(n for n in sk.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'].default_value=(.83,.51,.32,1)
sk.diffuse_color=(.83,.51,.32,1)
for o in scene.objects:
    if not o.type=='MESH' or o==b:continue
    name=o.name
    if name.startswith(('Eye_','Iris','Catchlight','Upper eyeliner','Lower lash','Outer lash')):
        # Eye whites become tall ovals. Iris fills the opening like the reference.
        s=1 if ('1' in name and '-1' not in name) or name=='Eye_L' else -1
        cx=s*.044
        for v in o.data.vertices:
            p=o.matrix_world@v.co
            p.x=cx+(p.x-cx)*.96
            p.z=1.467+(p.z-1.467)*1.32
            if name.startswith(('Iris','Catchlight')):
                p.x=cx+(p.x-cx)*1.12;p.z=1.467+(p.z-1.467)*1.10
            v.co=o.matrix_world.inverted()@p
    elif name.startswith('Brow'):
        for v in o.data.vertices:v.co.z+=.009

# A tiny closed mouth line replaces the visible opening insert.
o=bpy.data.objects['Mouth opening']
for v in o.data.vertices:
    v.co.x*=1.25;v.co.z=1.398+(v.co.z-1.389)*.22;v.co.y=-.121
lip=material('Blueprint soft mouth line',(.24,.085,.045));o.data.materials.clear();o.data.materials.append(lip)

# The reference workwear has more pronounced tapered folds than the first pass.
for o in list(scene.objects):
    if o.name.startswith('Trouser_Leg'):
        for v in o.data.vertices:
            p=v.co;cx=.08 if p.x>0 else -.08
            fold=1+.07*math.sin((p.z-.14)*65)
            p.x=cx+(p.x-cx)*fold;p.y=.003+(p.y-.003)*fold
            if p.z<.35:p.x=cx+(p.x-cx)*1.10
    if o.name.startswith('ReflectiveKneeBand'):
        for v in o.data.vertices:
            cx=.08 if v.co.x>0 else -.08
            v.co.x=cx+(v.co.x-cx)*1.08;v.co.y=-.023+(v.co.y+.023)*1.12

# Place the yellow clip on the upper left side of the new fringe.
clip=bpy.data.objects['YellowHairClip.L']
for v in clip.data.vertices:v.co.x+=.012;v.co.y-=.012;v.co.z+=.012
scene.world.color=(.8,.8,.8)
bg=next(n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.85,.85,.85,1)
scene.view_settings.view_transform='Standard'
scene.view_settings.exposure=-.6
scene['reference_revision']='User rejected prior likeness. Eye sockets, mouth, new faceted layered hair and cloth silhouette rebuilt against supplied turnaround.'
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'engineer-reference-v2.blend'))
print('REFERENCE_REDESIGN_SAVED')
