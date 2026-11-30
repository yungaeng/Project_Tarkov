"""Live Blender wardrobe pass; preserves the appended FaceMakeup source meshes."""
import bpy, math, os, json, random
from mathutils import Vector, Quaternion

ROOT = r'F:\Git Repository\Project_Tarkov'
OUT = os.path.join(ROOT, 'Assets/ArtSource/Characters/FacilitiesEngineer/Animated')
os.makedirs(OUT, exist_ok=True)
scene = bpy.context.scene
random.seed(41)

def collection(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name); scene.collection.children.link(c)
    return c

cloth = collection('20_WORKSUIT_INTEGRATED_HOOD')
pants = collection('21_CARGO_TROUSERS')
boots = collection('22_WORK_BOOTS')
gear = collection('23_UTILITY_ACCESSORIES')
studio = collection('90_ANIMATED_STUDIO')

def mat(name, rgb, metallic=0, roughness=.8):
    m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, 1); m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (*rgb, 1)
    p.inputs['Roughness'].default_value = roughness
    p.inputs['Metallic'].default_value = metallic
    return m

charcoal = mat('Animated / charcoal work fabric', (.105,.091,.108))
edge = mat('Animated / fabric seam', (.16,.14,.16))
grey = mat('Animated / hood and cuffs', (.47,.43,.40))
orange = mat('Animated / safety orange', (.98,.34,.018))
brown = mat('Animated / brown leather', (.18,.105,.068))
sole = mat('Animated / boot sole', (.065,.045,.036))
dark = mat('Animated / glove palm', (.055,.043,.039))
brass = mat('Animated / brass', (.58,.34,.095), .65, .35)
paper = mat('Animated / notebook paper', (.85,.80,.68))
skin = mat('Animated / warm skin', (.92,.62,.40))

def mesh(name, vs, fs, col, material, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.update()
    o = bpy.data.objects.new(name, me); col.objects.link(o); me.materials.append(material)
    for f in me.polygons: f.use_smooth = smooth
    o['created_pass'] = '20261130'; return o

def box(name, pos, size, col, material, bevel=0):
    p=Vector(pos); x,y,z=[s/2 for s in size]
    vs=[p+Vector((i*x,j*y,k*z)) for i,j,k in [(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]]
    o=mesh(name,vs,[(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)],col,material)
    if bevel:
        m=o.modifiers.new('Small crafted bevel','BEVEL');m.width=bevel;m.segments=1
    return o

def loft(name, rings, col, material, n=12, axis=None, cap=False):
    # Rings: centre XYZ and two radii; default cross section is XY.
    vs=[]
    if axis:
        d=Vector(axis).normalized(); u=Vector((0,1,0)); v=d.cross(u).normalized()
    else: u=Vector((1,0,0));v=Vector((0,1,0))
    for j,(x,y,z,a,b) in enumerate(rings):
        for i in range(n):
            t=2*math.pi*i/n
            vs.append(Vector((x,y,z))+u*(a*math.cos(t))+v*(b*math.sin(t)))
    fs=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(rings)-1) for i in range(n)]
    if cap: fs += [tuple(reversed(range(n))),tuple((len(rings)-1)*n+i for i in range(n))]
    return mesh(name,vs,fs,col,material)

def path(name, points, radius, col, material, sides=6):
    vs=[]
    for j,p in enumerate(points):
        p=Vector(p);a=Vector(points[max(0,j-1)]);b=Vector(points[min(len(points)-1,j+1)])
        d=(b-a).normalized();u=d.cross(Vector((0,0,1)))
        if u.length<.01: u=d.cross(Vector((0,1,0)))
        u.normalize();v=d.cross(u).normalized()
        for i in range(sides):
            t=2*math.pi*i/sides;vs.append(p+radius*(u*math.cos(t)+v*math.sin(t)))
    fs=[(j*sides+i,j*sides+(i+1)%sides,(j+1)*sides+(i+1)%sides,(j+1)*sides+i) for j in range(len(points)-1) for i in range(sides)]
    return mesh(name,vs,fs,col,material)

def ring(name, center, radius, thickness, col, material, n=20):
    x,y,z=center
    pts=[(x+radius*math.cos(2*math.pi*i/n),y,z+radius*math.sin(2*math.pi*i/n)) for i in range(n+1)]
    return path(name,pts,thickness,col,material,5)

body=bpy.data.objects['Engineer_BaseBody_A']
body.data.materials[0]=skin
body['source_asset']='FaceMakeup/engineer-face-makeup-v1.blend; original topology preserved'

# Waist to shoulder: generously fitted torso with a narrow neck opening.
loft('WorkSuit_Torso',[(0,-.006,z,a,b) for z,a,b in [(.94,.111,.092),(.97,.116,.097),(1.025,.109,.101),(1.08,.112,.119),(1.14,.129,.14),(1.20,.144,.128),(1.245,.153,.107),(1.27,.13,.088),(1.295,.052,.055)]],cloth,charcoal,16)
for s in [-1,1]:
    pts=[(s*.127,.001,1.251,.060,.061),(s*.155,.002,1.208,.060,.062),(s*.18,.001,1.158,.056,.056),(s*.20,-.002,1.11,.054,.052),(s*.217,-.004,1.066,.053,.051),(s*.226,-.006,1.044,.051,.048)]
    loft('WorkSuit_Sleeve.'+str(s),pts,cloth,charcoal,12,axis=(s*.1,0,-.22))
    loft('WorkSuit_RolledCuff.'+str(s),[(s*.217,-.004,1.068,.056,.055),(s*.22,-.005,1.061,.061,.058),(s*.234,-.007,1.03,.061,.058),(s*.237,-.008,1.024,.053,.050)],cloth,grey,12,axis=(s*.1,0,-.22))
    # Front chest pockets follow chest rather than the narrow waist.
    box('ChestPocket.'+str(s),(s*.068,-.129,1.153),(.069,.025,.091),cloth,charcoal,.006)
    box('ChestFlap.'+str(s),(s*.068,-.145,1.192),(.075,.012,.022),cloth,edge,.003)
    box('ChestTab.'+str(s),(s*.068,-.153,1.19),(.019,.005,.006),cloth,orange)
    box('UpperSleeveOrange.'+str(s),(s*.172,-.058,1.192),(.031,.009,.016),cloth,orange)
    path('HoodDrawstring.'+str(s),[(s*.041,-.061,1.287),(s*.047,-.105,1.24),(s*.045,-.15,1.18)],.0027,cloth,grey)
    box('DrawstringFerrule.'+str(s),(s*.045,-.15,1.176),(.006,.006,.013),cloth,brass)
path('Collar_IntegratedHood',[(-.047,-.025,1.297),(-.067,-.063,1.28),(-.048,-.107,1.254),(0,-.125,1.227),(.048,-.107,1.254),(.067,-.063,1.28),(.047,-.025,1.297)],.012,cloth,grey,8)
# Sculpted lowered hood: top attached at nape, lower point drapes on back.
hoodvs=[(-.048,.025,1.298),(.048,.025,1.298),(-.103,.063,1.264),(.103,.063,1.264),(-.105,.093,1.225),(.105,.093,1.225),(-.069,.118,1.184),(.069,.118,1.184),(0,.126,1.157),(0,.082,1.271),(0,.113,1.222)]
hood=mesh('IntegratedHood_Lowered',hoodvs,[(0,1,9),(0,9,2),(1,3,9),(2,9,10,4),(9,3,5,10),(4,10,6),(10,5,7),(6,10,8),(10,7,8)],cloth,grey)
th=hood.modifiers.new('Hood fabric thickness','SOLIDIFY');th.thickness=.004
path('HoodCenterSeam',[(0,.028,1.298),(0,.085,1.272),(0,.116,1.221),(0,.13,1.159)],.0009,cloth,edge)
path('FrontZipper',[(0,-.106,.949),(0,-.111,1.025),(0,-.13,1.10),(0,-.15,1.16),(0,-.129,1.225)],.0018,cloth,brown)
box('ZipperPull',(0,-.149,1.191),(.009,.005,.019),cloth,brass,.001)

# Yoke and cargo legs, broader than the body at every height.
loft('Trouser_HipYoke',[(0,-.005,z,a,b) for z,a,b in [(.975,.117,.097),(.94,.132,.106),(.89,.143,.108),(.84,.146,.109),(.80,.135,.101)]],pants,charcoal,16)
for s in [-1,1]:
    leg=[(s*x,y,z,a,b) for x,y,z,a,b in [(.071,-.006,.866,.075,.109),(.073,-.016,.81,.078,.103),(.078,-.031,.74,.077,.097),(.08,-.033,.67,.073,.09),(.08,-.027,.61,.067,.081),(.08,-.015,.55,.062,.078),(.081,-.004,.50,.063,.078),(.081,.003,.44,.067,.074),(.08,.012,.38,.064,.067),(.08,.016,.32,.059,.058),(.079,.018,.26,.059,.056),(.078,.016,.21,.055,.053),(.078,.009,.165,.054,.05),(.078,.005,.142,.046,.044)]]
    o=loft('Trouser_Leg.'+str(s),leg,pants,charcoal,12)
    # A slight ring stagger gives angular cloth folds without sculpted noise.
    for v in o.data.vertices:
        j=v.index//12
        if j in [4,6,8,10,12]: v.co.x += s*.005*math.sin(v.index*1.7)
    for z,cx,yy,w,h in [(.726,.115,-.080,.065,.11),(.433,.101,-.065,.067,.08)]:
        box('CargoPocket.'+str(s)+'.'+str(z),(s*cx,yy,z),(w,.036,h),pants,charcoal,.004)
        box('CargoFlap.'+str(s)+'.'+str(z),(s*cx,yy-.023,z+h*.43),(w+.004,.014,.025),pants,edge,.002)
        box('CargoOrange.'+str(s)+'.'+str(z),(s*cx,yy-.032,z+h*.40),(.025,.004,.008),pants,orange)
    box('RearPocket.'+str(s),(s*.067,.105,.866),(.075,.019,.075),pants,charcoal,.004)
    box('RearPocketTab.'+str(s),(s*.067,.119,.898),(.025,.005,.009),pants,orange)
    loft('ReflectiveKneeBand.'+str(s),[(s*.08,-.023,z,.068,.083) for z in [.593,.606]],pants,grey,12)
    # Broad boots cover the source feet, including their forward toes.
    box('BootSole.'+str(s),(s*.075,-.061,.018),(.119,.253,.035),boots,sole,.009)
    box('BootToe.'+str(s),(s*.075,-.106,.057),(.111,.159,.068),boots,brown,.018)
    loft('BootUpper.'+str(s),[(s*.075,-.014,z,a,b) for z,a,b in [(.043,.054,.094),(.08,.052,.076),(.12,.05,.054),(.165,.046,.047),(.18,.044,.045)]],boots,brown,12,cap=True)
    box('BootTongue.'+str(s),(s*.075,-.067,.126),(.047,.012,.105),boots,edge,.004)
    box('BootOrangeTongue.'+str(s),(s*.075,-.075,.17),(.022,.004,.026),boots,orange)
    box('BootRearPull.'+str(s),(s*.075,.034,.175),(.018,.007,.039),boots,orange)
    for j in range(5):
        z=.084+j*.016; y=-.083+j*.003
        path('BootLace.'+str(s)+'.'+str(j),[(s*.075-.025,y,z+.01),(s*.075+.025,y-.003,z)],.0015,boots,grey,5)
    for dx in [-.04,0,.04]:
        for yy in [-.163,-.11,.015,.045]:box('BootTread.'+str(s),(s*.075+dx,yy,.008),(.026,.026,.014),boots,sole)

loft('UtilityBelt',[(0,-.004,z,.12,.106) for z in [.95,.979]],gear,brown,20)
box('BeltBuckle',(0,-.115,.964),(.046,.012,.031),gear,brass,.003)
box('BuckleInset',(0,-.123,.964),(.032,.004,.018),gear,brown)
for x in [-.093,-.048,.048,.093]:box('BeltLoop.'+str(x),(x,-.08,.966),(.012,.014,.049),gear,brown)
box('NotebookPouch.L',(.13,-.067,.861),(.076,.053,.093),gear,brown,.006)
box('PouchFlap.L',(.13,-.099,.89),(.08,.014,.026),gear,brown,.003)
box('PouchSnap.L',(.13,-.108,.891),(.014,.004,.009),gear,brass)
box('Notebook.L',(.125,-.06,.93),(.043,.02,.077),gear,paper,.002)
box('ToolPencil.L',(.155,-.064,.932),(.009,.009,.084),gear,orange,.001)
ring('KeyRing.L',(.071,-.126,.926),.018,.0022,gear,brass)
for j in range(3):
    x=.062+j*.01
    ring('KeyHead.'+str(j),(x,-.134,.896-j*.004),.006,.0016,gear,brass,12)
    box('KeyStem.'+str(j),(x,-.134,.878-j*.004),(.004,.004,.028),gear,brass)
    box('KeyTooth.'+str(j),(x+.004,-.134,.868-j*.004),(.008,.004,.005),gear,brass)
box('SpareGlovePalm.R',(-.145,-.064,.875),(.055,.023,.064),gear,orange,.004)
box('SpareGloveStrap.R',(-.145,-.077,.905),(.058,.008,.012),gear,brown)
for j in range(4):
    x=-.167+j*.014
    box('SpareGloveFinger.R.'+str(j),(x,-.065,.831-abs(j-1.4)*.004),(.012,.023,.047),gear,orange,.003)
box('SpareGloveThumb.R',(-.109,-.071,.865),(.017,.024,.042),gear,orange,.003)
clip=box('YellowHairClip.L',(.089,-.096,1.521),(.037,.008,.009),gear,brass,.001)
clip.rotation_euler.y=-.38

# Glove geometry follows existing hand surfaces rather than replacing the fingers.
for s in [-1,1]:
    selected=[]
    for f in body.data.polygons:
        co=body.matrix_world@f.center
        if co.x*s>.248 and co.z<.893: selected.append(f)
    ids=sorted({i for f in selected for i in f.vertices});remap={i:j for j,i in enumerate(ids)}
    vs=[body.matrix_world@(body.data.vertices[i].co+body.data.vertices[i].normal*.0017) for i in ids]
    glove=mesh('WornGlove.'+str(s),vs,[tuple(remap[i] for i in f.vertices) for f in selected],gear,orange)
    glove.data.materials.append(dark)
    for f in glove.data.polygons:
        if f.center.y<-.034 or f.center.z<.77:f.material_index=1
    loft('GloveWristStrap.'+str(s),[(s*.274,-.017,z,.027,.032) for z in [.881,.895]],gear,brown,10)

# Reference remains an editable hidden scene object, with the image packed into the blend.
refs=collection('98_REFERENCE_IMAGES')
for name,file in [('Turnaround','orthographic-turnaround-20261130.png'),('BaldHead','bald-head-20261130.png'),('CostumeBack','costume-back-20261130.png')]:
    im=bpy.data.images.load(os.path.join(ROOT,'output/character-blueprints',file),check_existing=True);im.pack()
    o=bpy.data.objects.new('REF_'+name,None);refs.objects.link(o);o.empty_display_type='IMAGE';o.data=im;o.empty_display_size=1.8;o.hide_render=True;o.hide_set(True)

# Simple studio with stable orthographic cameras for repeatable comparisons.
world=bpy.data.worlds.new('Animated soft studio');world.use_nodes=True
next(n for n in world.node_tree.nodes if n.type=='BACKGROUND').inputs[0].default_value=(.68,.68,.68,1)
next(n for n in world.node_tree.nodes if n.type=='BACKGROUND').inputs[1].default_value=.5
scene.world=world
for name,pos,power,size in [('Key',(-3,-4,5),450,4),('Fill',(3,-2,3),300,3),('Rim',(0,3,4),450,3)]:
    d=bpy.data.lights.new('Animated_'+name,'AREA');d.energy=power;d.shape='DISK';d.size=size
    o=bpy.data.objects.new('Animated_'+name,d);studio.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat('-Z','Y').to_euler()
for name,pos in [('Front',(0,-4,.81)),('Back',(0,4,.81)),('Right',(4,0,.81)),('Left',(-4,0,.81)),('Beauty',(2.6,-4,1.75))]:
    d=bpy.data.cameras.new('Review_'+name);d.type='ORTHO';d.ortho_scale=1.88
    o=bpy.data.objects.new('Review_'+name,d);studio.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,.81))-o.location).to_track_quat('-Z','Y').to_euler()
scene.camera=bpy.data.objects['Review_Front'];scene.render.resolution_x=850;scene.render.resolution_y=1050;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False
scene['character_requirements']='Integrated hood; hair chains; finger rig; facial shape keys. Engine unspecified; target triangles provisional.'
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'engineer-animated-v1.blend'))
print('WARDROBE_SAVED',OUT)
