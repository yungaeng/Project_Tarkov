"""Fresh character geometry. No mesh/library imports from prior character drafts."""
import bpy, bmesh, math, os, json
from mathutils import Vector

ROOT=r'F:\Git Repository\Project_Tarkov'
OUT=os.path.join(ROOT,'Assets/ArtSource/Characters/FacilitiesEngineer/Fresh')
os.makedirs(OUT,exist_ok=True)
previous=bpy.context.scene
scene=bpy.data.scenes.new('Engineer Fresh - Blueprint')
bpy.context.window.scene=scene
bpy.data.scenes.remove(previous)

def col(name):
    c=bpy.data.collections.new(name);scene.collection.children.link(c);return c
bodycol=col('01_NEW_BODY');facecol=col('02_NEW_FACE');eyecol=col('03_NEW_EYES');garmentcol=col('10_NEW_WORKSUIT');pantscol=col('11_NEW_CARGO');bootcol=col('12_NEW_BOOTS');gearcol=col('13_NEW_GEAR');rigcol=col('80_RIG');stagecol=col('90_STUDIO');refcol=col('98_REFERENCES')

def mat(name,c,metal=0,rough=.75):
    m=bpy.data.materials.new('Fresh / '+name);m.diffuse_color=(*c,1);m.use_nodes=True
    p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    return m
skin=mat('warm peach skin',(.78,.43,.25));earskin=mat('ear inset',(.58,.28,.17));white=mat('warm eye white',(.92,.88,.80));iris=mat('brown iris',(.22,.092,.026));irislight=mat('iris amber',(.37,.16,.048));pupil=mat('pupil',(.025,.011,.005));ink=mat('lash brown black',(.036,.018,.012));browmat=mat('brown brows',(.095,.037,.018));lip=mat('soft lip line',(.25,.072,.035));highlight=mat('eye catchlights',(1,1,1));charcoal=mat('charcoal workwear',(.075,.065,.08));clothlight=mat('cloth fold highlight',(.098,.085,.10));grey=mat('hood cuffs reflective fabric',(.43,.38,.35));orange=mat('safety orange',(.93,.29,.009));leather=mat('brown leather',(.135,.075,.043));rubber=mat('dark sole and glove palm',(.038,.025,.02));brass=mat('brass hardware',(.5,.28,.065),.65,.35);paper=mat('notebook',(.79,.74,.63))

def mesh(name,vs,fs,c,m,smooth=False):
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
    o=bpy.data.objects.new(name,me);c.objects.link(o);me.materials.append(m)
    for p in me.polygons:p.use_smooth=smooth
    o['provenance']='new procedural mesh from supplied blueprint; no prior character mesh'
    return o

def loft(name,rings,c,m,n=16,direction=None,cap=True,smooth=False,fold=False):
    if direction:
        d=Vector(direction).normalized();u=Vector((0,1,0));v=d.cross(u).normalized()
    else:u=Vector((1,0,0));v=Vector((0,1,0))
    vs=[]
    for j,(x,y,z,a,b) in enumerate(rings):
        for i in range(n):
            t=2*math.pi*i/n
            dr=1+.045*math.sin(i*2.3+j*1.8) if fold and 0<j<len(rings)-1 else 1
            vs.append(Vector((x,y,z))+dr*(u*a*math.cos(t)+v*b*math.sin(t)))
    fs=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(rings)-1) for i in range(n)]
    if cap:fs += [tuple(reversed(range(n))),tuple((len(rings)-1)*n+i for i in range(n))]
    return mesh(name,vs,fs,c,m,smooth)

def box(name,p,size,c,m,bevel=0):
    x,y,z=p;a,b,d=[v/2 for v in size]
    vs=[(x+i*a,y+j*b,z+k*d) for i,j,k in [(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]]
    o=mesh(name,vs,[(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)],c,m)
    if bevel:
        mo=o.modifiers.new('Crafted bevel','BEVEL');mo.width=bevel;mo.segments=1
    return o

def tube(name,pts,r,c,m,n=6):
    vs=[]
    for j,p in enumerate(pts):
        d=(Vector(pts[min(j+1,len(pts)-1)])-Vector(pts[max(j-1,0)])).normalized()
        u=d.cross(Vector((0,0,1)))
        if u.length<.01:u=d.cross(Vector((0,1,0)))
        u.normalize();v=d.cross(u).normalized()
        for i in range(n):
            t=2*math.pi*i/n;vs.append(Vector(p)+r*(u*math.cos(t)+v*math.sin(t)))
    fs=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(pts)-1) for i in range(n)]
    return mesh(name,vs,fs,c,m,True)

def ring(name,p,r,th,c,m,n=24):
    return tube(name,[(p[0]+r*math.cos(2*math.pi*i/n),p[1],p[2]+r*math.sin(2*math.pi*i/n)) for i in range(n+1)],th,c,m,5)

# Head profile is authored from the bald-front/profile reference, not an inherited face.
PROFILE=[(1.352,.004,.025,.025),(1.361,.029,.051,.036),(1.375,.05,.070,.05),(1.393,.073,.087,.065),(1.413,.089,.097,.077),(1.438,.100,.104,.087),(1.465,.105,.108,.095),(1.491,.105,.106,.099),(1.518,.103,.096,.100),(1.544,.097,.082,.094),(1.567,.082,.063,.081),(1.588,.060,.041,.062),(1.603,.033,.021,.035),(1.610,.003,.003,.003)]

def profile(z):
    for a,b in zip(PROFILE,PROFILE[1:]):
        if a[0]<=z<=b[0]:
            t=(z-a[0])/(b[0]-a[0]);return tuple(a[k]*(1-t)+b[k]*t for k in range(1,4))
    return PROFILE[0][1:] if z<PROFILE[0][0] else PROFILE[-1][1:]

def face_y(x,z):
    rx,fr,bk=profile(z)
    y=-fr*max(0,1-(abs(x)/max(rx,.001))**3.1)**.5
    nose=.014*math.exp(-(x/.012)**2-((z-1.438)/.014)**2)
    bridge=.003*math.exp(-(x/.009)**2-((z-1.458)/.025)**2)
    lips=.002*math.exp(-(x/.018)**2-((z-1.410)/.008)**2)
    return y-nose-bridge-lips

vs=[];N=48
for z,rx,fr,bk in PROFILE:
    for i in range(N):
        t=2*math.pi*i/N;x=rx*math.cos(t)
        y=face_y(x,z) if math.sin(t)<0 else bk*math.sin(t)
        vs.append((x,y,z))
fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(len(PROFILE)-1) for i in range(N)]
fs += [tuple(reversed(range(N))),tuple((len(PROFILE)-1)*N+i for i in range(N))]
head=mesh('Fresh_Head',vs,fs,facecol,skin,True)
head['reference']='bald-head-20261130.png; new front/profile landmarks'
neck=loft('Fresh_Neck',[(0,.018,z,a,b) for z,a,b in [(1.271,.047,.042),(1.303,.033,.032),(1.345,.029,.03),(1.374,.033,.032)]],bodycol,skin,20,smooth=True)
for s in [-1,1]:
    # Ear outline is a shaped solid, with a darker shallow inner bowl.
    ear=loft('Fresh_Ear.'+str(s),[(s*.103,.003,1.447,.014,.021),(s*.112,.003,1.452,.014,.027),(s*.117,.003,1.458,.009,.019)],facecol,skin,12,direction=(s,0,.15),smooth=True)
    ear['rigid_bone']='Head'
    pts=[(s*(.112+.005*math.sin(t)),-.013,1.453+.016*math.cos(t)) for t in [i*math.pi/10 for i in range(15)]]
    tube('Fresh_EarFold.'+str(s),pts,.0016,facecol,earskin,5)

def eye_patch(name,cx,cz,rx,rz,material,offset,rings=4,n=32):
    vv=[(cx,face_y(cx,cz)-offset,cz)]
    for j in range(1,rings+1):
        r=j/rings
        for i in range(n):
            a=2*math.pi*i/n;x=cx+rx*r*math.cos(a);z=cz+rz*r*math.sin(a)
            y=face_y(x,z)-offset-.0035*(1-r*r)
            vv.append((x,y,z))
    ff=[(0,1+i,1+(i+1)%n) for i in range(n)]
    for j in range(rings-1):
        a=1+j*n;b=a+n
        ff += [(a+i,a+(i+1)%n,b+(i+1)%n,b+i) for i in range(n)]
    return mesh(name,vv,ff,eyecol,material,True)

EYE_Z=1.475
for s in [-1,1]:
    side='L' if s>0 else 'R';cx=s*.046
    eye_patch('Fresh_EyeWhite.'+side,cx,EYE_Z,.027,.034,white,.001)
    eye_patch('Fresh_Iris.'+side,cx,EYE_Z-.001,.017,.026,iris,.0075,3)
    eye_patch('Fresh_IrisAmber.'+side,cx,EYE_Z-.008,.0135,.014,irislight,.0085,2)
    eye_patch('Fresh_Pupil.'+side,cx,EYE_Z-.001,.0082,.018,pupil,.010,2)
    for k,dx,dz,rx in [(0,-.006,.012,.0034),(1,.006,.009,.0018)]:
        eye_patch('Fresh_Catchlight.'+side+'.'+str(k),cx+dx,EYE_Z+dz,rx,rx*1.15,highlight,.012,1,12)
    pts=[]
    for i in range(19):
        a=math.pi*i/18;x=cx+.027*math.cos(a);z=EYE_Z+.034*math.sin(a)
        pts.append((x,face_y(x,z)-.0027,z))
    tube('Fresh_UpperLash.'+side,pts,.0018,eyecol,ink,6)
    outer=cx+s*.027
    wing=mesh('Fresh_LashWing.'+side,[(outer,face_y(outer,EYE_Z)-.003,EYE_Z),(outer+s*.006,face_y(outer,EYE_Z+.007)-.004,EYE_Z+.007),(outer-s*.001,face_y(outer,EYE_Z+.013)-.004,EYE_Z+.013)],[(0,1,2)],eyecol,ink)
    pts=[]
    for i in range(15):
        a=math.pi+math.pi*i/14;x=cx+.027*math.cos(a);z=EYE_Z+.034*math.sin(a)
        pts.append((x,face_y(x,z)-.002,z))
    tube('Fresh_LowerLid.'+side,pts,.0007,eyecol,browmat,5)
    # Brow is a tapered ribbon, not a cylindrical eyebrow.
    vv=[]
    for i in range(9):
        t=i/8;x=cx-.028+.056*t;z=1.523+.008*math.sin(math.pi*t)
        width=.001+.003*math.sin(math.pi*t)
        vv.extend([(x,face_y(x,z)-.001,z-width),(x,face_y(x,z)-.001,z+width)])
    mesh('Fresh_Brow.'+side,vv,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(8)],facecol,browmat,True)

# Closed, neutral mouth with enough radial geometry to open as a shape key.
mouth=eye_patch('Fresh_Mouth',0,1.409,.009,.00065,lip,.0019,2,24)
for o in [head,neck,mouth]+list(facecol.objects)+list(eyecol.objects):o['rigid_bone']='Head' if o!=neck else 'Neck'

# Dedicated studio, no decoration in the modelling silhouette.
world=bpy.data.worlds.new('Fresh white studio');world.use_nodes=True;scene.world=world
bg=next(n for n in world.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.82,.82,.82,1);bg.inputs[1].default_value=.45
for name,pos,power,size in [('Key',(-3,-4,5),400,4),('Fill',(3,-2,3),230,3),('Rim',(0,3,4),350,3)]:
    d=bpy.data.lights.new('Fresh_'+name,'AREA');d.energy=power;d.shape='DISK';d.size=size
    o=bpy.data.objects.new('Fresh_'+name,d);stagecol.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat('-Z','Y').to_euler()
for name,pos,target,scale in [('Front',(0,-4,.82),(0,0,.82),1.85),('Back',(0,4,.82),(0,0,.82),1.85),('Right',(4,0,.82),(0,0,.82),1.85),('Left',(-4,0,.82),(0,0,.82),1.85),('FaceFront',(0,-3,1.48),(0,0,1.48),.34),('FaceRight',(3,0,1.48),(0,0,1.48),.34),('FaceBeauty',(2,-4,1.52),(0,0,1.48),.36)]:
    d=bpy.data.cameras.new('FreshCamera_'+name);d.type='ORTHO';d.ortho_scale=scale
    o=bpy.data.objects.new('FreshCamera_'+name,d);stagecol.objects.link(o);o.location=pos;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
scene.camera=bpy.data.objects['FreshCamera_FaceFront'];scene.render.resolution_x=1000;scene.render.resolution_y=1000;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='Standard';scene.view_settings.exposure=-.7
scene['source']='User supplied blueprint images; every character mesh created from scratch'
scene['scope']='Fresh face and character; no old character geometry. Hair excluded until face/body match.'
scene['paid_services_used']=False
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'engineer-fresh-v1.blend'))
print('FRESH_HEAD_SAVED',len(head.data.vertices),len(head.data.polygons))
