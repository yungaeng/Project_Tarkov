"""Build a separate editable wardrobe around the existing engineer mesh in live Blender."""
import bpy, math, os, json
from mathutils import Vector, Matrix
OUT = r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\FacilitiesEngineer\Modular'
os.makedirs(OUT, exist_ok=True)
source = bpy.data.objects['시설 엔지니어 전체 이동']
scene = bpy.data.scenes.new('Engineer Modular Wardrobe')
scene.render.engine = 'BLENDER_EEVEE'
rootcol = bpy.data.collections.new('ENGINEER_MODULAR')
scene.collection.children.link(rootcol)
def collection(name):
    c=bpy.data.collections.new(name);rootcol.children.link(c);return c
bodycol=collection('01_BODY_FACE_HAIR')
basecol=collection('02_BASE_LAYER')
jacketcol=collection('03_JACKET_HOODIE')
pantscol=collection('04_CARGO_PANTS')
bootscol=collection('05_BOOTS')
toolscol=collection('06_BELT_TOOLS')
glassescol=collection('07_GLASSES')
stagecol=collection('90_STUDIO')
copies={}
for src in [source]+list(source.children_recursive):
    o=src.copy()
    if src.data:o.data=src.data.copy()
    copies[src]=o
    n=src.name
    c=basecol if any(t in n for t in ['실측','레이스','신체맞춤']) else glassescol if any(t in n for t in ['안경','코 브리지','코받침']) and '얼굴' not in n else bodycol
    c.objects.link(o)
for src,o in copies.items():
    o.parent=copies.get(src.parent)
    o.matrix_parent_inverse=src.matrix_parent_inverse.copy()
    o.matrix_basis=src.matrix_basis.copy()
    for con in o.constraints:
        if hasattr(con,'target') and con.target in copies:con.target=copies[con.target]
root=copies[source];root.name='Engineer_Control';root.location.x+=4.1
root['source_file']=bpy.data.filepath
root['wardrobe_help']='Toggle the numbered wardrobe collections in the Outliner. Body is complete underneath. No animation rig.'
scene['reference_image']=r'F:\Git Repository\Project_Tarkov\docs\img\둥근 안경의 설비 공대생.png'
scene['generation']='Existing engineer mesh preserved; separately modelled editable clothing.'
def mat(name,color,metal=0,rough=.7):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');p.inputs['Base Color'].default_value=(*color,1);p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    return m
navy=mat('Workwear - charcoal blue',(.075,.095,.13));seam=mat('Workwear seams',(.19,.23,.28));grey=mat('Hoodie warm grey',(.36,.35,.33));orange=mat('Safety orange',(.95,.29,.025));rubber=mat('Boot rubber',(.035,.028,.024));leather=mat('Boot leather',(.12,.085,.055));gold=mat('Brass hardware',(.5,.29,.09),.7,.3);dark=mat('Utility black',(.035,.04,.045));paper=mat('Notebook paper',(.8,.77,.65));silver=mat('Steel',(.45,.5,.56),.8,.3)
def mesh(name,verts,faces,c,m,sub=0,solid=0):
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new(name,me);c.objects.link(o);me.materials.append(m)
    for p in me.polygons:p.use_smooth=True
    if sub:
        mo=o.modifiers.new('Editable smooth cloth','SUBSURF');mo.levels=sub;mo.render_levels=sub
    if solid:
        mo=o.modifiers.new('Garment thickness','SOLIDIFY');mo.thickness=solid;mo.offset=-1
    return o
def tube(name,rings,c,m,axis='Z',N=32,solid=.004,sub=1):
    vs=[]
    for x,y,z,a,b in rings:
        for i in range(N):
            t=2*math.pi*i/N
            vs.append((x+a*math.cos(t),y+b*math.sin(t),z) if axis=='Z' else (x,y+a*math.cos(t),z+b*math.sin(t)))
    fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(len(rings)-1) for i in range(N)]
    return mesh(name,vs,fs,c,m,sub,solid)
def curve(name,pts,c,m,r=.002):
    cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.bevel_depth=r;cu.bevel_resolution=3
    sp=cu.splines.new('BEZIER');sp.bezier_points.add(len(pts)-1)
    for p,co in zip(sp.bezier_points,pts):p.co=co;p.handle_left_type='AUTO';p.handle_right_type='AUTO'
    ob=bpy.data.objects.new(name,cu);c.objects.link(ob);cu.materials.append(m);return ob
def box(name,loc,size,c,m,bevel=.006):
    x,y,z=loc;a,b,d=[v/2 for v in size]
    vs=[(x+i*a,y+j*b,z+k*d) for i,j,k in [(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]]
    o=mesh(name,vs,[(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)],c,m)
    mo=o.modifiers.new('Rounded edges','BEVEL');mo.width=bevel;mo.segments=3
    mo=o.modifiers.new('Weighted corner normals','WEIGHTED_NORMAL');return o
# A jacket with a generous silhouette and separately editable sleeves and knit cuffs.
tube('Jacket - torso',[(0,0,z,a,b) for z,a,b in [(1.075,.142,.12),(1.083,.147,.124),(1.13,.15,.126),(1.22,.15,.135),(1.33,.157,.14),(1.43,.166,.128),(1.48,.165,.095),(1.52,.10,.075),(1.545,.06,.065),(1.55,.06,.065)]],jacketcol,navy)
for s in [-1,1]:
    tube('Jacket sleeve '+str(s),[(s*x,.025,1.48,a,b) for x,a,b in [(.13,.084,.079),(.17,.08,.075),(.24,.069,.067),(.32,.065,.065),(.4,.06,.059),(.46,.055,.055),(.48,.055,.055)]],jacketcol,navy,axis='X')
    tube('Rolled grey cuff '+str(s),[(s*x,.025,1.48,a,b) for x,a,b in [(.465,.057,.057),(.47,.063,.063),(.49,.063,.063),(.495,.055,.055)]],jacketcol,grey,axis='X')
    box('Chest pocket '+str(s),(s*.092,-.137,1.345),(.083,.018,.105),jacketcol,navy)
    box('Chest pocket flap '+str(s),(s*.092,-.152,1.39),(.086,.012,.025),jacketcol,seam,.003)
    box('Pocket brass snap '+str(s),(s*.092,-.16,1.389),(.007,.004,.007),jacketcol,gold,.002)
    box('Shoulder safety tab '+str(s),(s*.265,-.04,1.495),(.055,.008,.023),jacketcol,orange,.002)
    curve('Hood drawstring '+str(s),[(s*.042,-.075,1.54),(s*.049,-.12,1.45),(s*.051,-.148,1.35)],jacketcol,grey,.003)
    box('Drawstring tip '+str(s),(s*.051,-.148,1.343),(.007,.007,.016),jacketcol,gold,.002)
curve('Hood collar grey rim',[(-.075,-.04,1.54),(-.088,-.09,1.51),(0,-.139,1.43),(.088,-.09,1.51),(.075,-.04,1.54)],jacketcol,grey,.017)
tube('Hood - folded rear fabric',[(0,.038,z,a,b) for z,a,b in [(1.45,.09,.06),(1.49,.11,.08),(1.55,.10,.08),(1.58,.07,.065)]],jacketcol,grey)
curve('Jacket center zipper',[(0,-.125,1.09),(0,-.13,1.18),(0,-.145,1.32),(0,-.137,1.43)],jacketcol,gold,.002)
box('Zipper pull',(0,-.15,1.39),(.012,.006,.025),jacketcol,gold,.002)
for s in [-1,1]:
    curve('Jacket side stitching '+str(s),[(s*.122,-.076,1.10),(s*.13,-.082,1.26),(s*.14,-.07,1.42)],jacketcol,seam,.001)
# Pants retain roomy cargo legs, with waistband and gusset as separate editable parts.
tube('Pants - hip yoke',[(0,.006,z,a,b) for z,a,b in [(1.10,.149,.117),(1.085,.153,.122),(1.02,.16,.124),(.96,.16,.124),(.925,.15,.112)]],pantscol,navy)
for s in [-1,1]:
    tube('Cargo leg '+str(s),[(s*x,y,z,a,b) for x,y,z,a,b in [(.077,.003,.97,.081,.116),(.079,-.005,.92,.08,.112),(.087,-.015,.83,.074,.105),(.093,-.02,.72,.068,.085),(.098,-.008,.59,.065,.079),(.099,.013,.5,.066,.074),(.098,.025,.43,.06,.068),(.096,.03,.32,.055,.061),(.094,.032,.22,.05,.057),(.092,.03,.15,.052,.06),(.092,.03,.14,.05,.058)]],pantscol,navy)
    box('Cargo outer pocket '+str(s),(s*.153,-.019,.75),(.045,.15,.17),pantscol,navy,.012)
    box('Cargo flap '+str(s),(s*.175,-.02,.815),(.02,.16,.038),pantscol,seam,.005)
    box('Cargo orange tab '+str(s),(s*.187,-.06,.805),(.006,.022,.023),pantscol,orange,.002)
    box('Knee reinforced panel '+str(s),(s*.098,-.068,.49),(.096,.022,.135),pantscol,seam,.012)
    curve('Pants front seam '+str(s),[(s*.1,-.115,.9),(s*.105,-.095,.7),(s*.105,-.068,.51),(s*.10,-.034,.24)],pantscol,seam,.001)
    # Practical boots; each upper and sole is editable and removable with its collection.
    box('Boot sole '+str(s),(s*.093,-.008,.035),(.108,.213,.044),bootscol,rubber,.016)
    box('Boot rounded toe '+str(s),(s*.093,-.05,.076),(.102,.135,.075),bootscol,leather,.025)
    tube('Boot ankle '+str(s),[(s*.093,.029,z,a,b) for z,a,b in [(.055,.05,.063),(.1,.052,.068),(.18,.052,.064),(.19,.052,.064)]],bootscol,leather)
    tube('Boot top collar '+str(s),[(s*.093,.029,z,.054,.066) for z in [.174,.176,.192,.194]],bootscol,rubber)
    box('Boot tongue '+str(s),(s*.093,-.035,.137),(.055,.016,.095),bootscol,dark,.005)
    for j in range(5):
        z=.095+j*.017
        curve('Lace '+str(s)+' '+str(j),[(s*.093-.026,-.047,z),(s*.093,-.054,z+.008),(s*.093+.026,-.047,z)],bootscol,paper,.0017)
        box('Tread '+str(s)+' '+str(j),(s*.093,-.09+j*.036,.015),(.112,.015,.013),bootscol,rubber,.002)
tube('Utility belt',[(0,.006,z,.158,.128) for z in [1.074,1.076,1.107,1.109]],toolscol,dark)
box('Belt buckle',(0,-.132,1.092),(.053,.015,.038),toolscol,gold,.005)
box('Buckle inset',(0,-.142,1.092),(.035,.006,.022),toolscol,dark,.002)
box('Tool pouch',(.158,-.045,.98),(.079,.115,.13),toolscol,dark,.01)
box('Pouch orange clasp',(.197,-.08,.995),(.008,.025,.037),toolscol,orange,.002)
box('Notebook',(.158,-.032,1.064),(.06,.068,.08),toolscol,paper,.004)
for i in range(3):
    box('Pencil '+str(i),(.13+i*.018,-.086,1.06),(.007,.008,.11),toolscol,orange if i!=1 else silver,.002)
curve('Keyring loop',[(-.137+.019*math.cos(i*math.tau/32),-.145,1.055+.019*math.sin(i*math.tau/32)) for i in range(33)],toolscol,gold,.0025)
for i in range(3):
    x=-.153+i*.014
    curve('Key '+str(i),[(x,-.149,1.044),(x,-.151,.995-i*.01),(x+.008,-.151,.995-i*.01)],toolscol,gold,.003)
# Orange work glove pair on the belt.
for j in range(2):
    x=-.174-j*.018;y=-.09+j*.018
    box('Glove palm '+str(j),(x,y,.93),(.055,.023,.075),toolscol,orange,.009)
    for f in range(4):
        xx=x-.02+f*.013
        curve('Glove finger '+str(j)+' '+str(f),[(xx,y,.909),(xx-.006,y-.006,.868+abs(f-1.5)*.007)],toolscol,orange,.006)
    curve('Glove thumb '+str(j),[(x+.025,y,.95),(x+.037,y-.008,.913)],toolscol,orange,.009)
    box('Glove dark cuff '+str(j),(x,y,.975),(.061,.028,.022),toolscol,dark,.004)
# Clearly expose wardrobe controls without scripts or add-ons.
for c in [jacketcol,pantscol,bootscol,toolscol,glassescol]:
    prop='show_'+c.name[3:].lower();root[prop]=True
    for o in c.objects:
        for field in ['hide_viewport','hide_render']:
            dr=o.driver_add(field).driver;dr.expression='not visible';v=dr.variables.new();v.name='visible';v.type='SINGLE_PROP';v.targets[0].id=root;v.targets[0].data_path='["'+prop+'"]'
world=bpy.data.worlds.new('White studio');world.use_nodes=True;next(n for n in world.node_tree.nodes if n.type=='BACKGROUND').inputs[0].default_value=(.65,.65,.65,1);scene.world=world
def target(o,point):o.rotation_euler=(Vector(point)-o.location).to_track_quat('-Z','Y').to_euler()
for name,loc,power,size in [('Key',(-3,-4,5),450,4),('Fill',(3,-2,3),220,3),('Rim',(0,3,4),350,3)]:
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;o=bpy.data.objects.new(name,d);stagecol.objects.link(o);o.location=loc;target(o,(0,0,1))
d=bpy.data.cameras.new('Engineer front');cam=bpy.data.objects.new('Engineer front',d);stagecol.objects.link(cam);cam.location=(0,-5,1.0);target(cam,(0,0,.94));d.type='ORTHO';d.ortho_scale=2.05;scene.camera=cam
scene.render.resolution_x=1000;scene.render.resolution_y=1100;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False
scene.view_settings.view_transform='AgX'
bpy.context.window.scene=scene
bpy.context.view_layer.update()
scene.render.filepath=os.path.join(OUT,'engineer-modular-front.png')
readme=bpy.data.texts.new('README - WARDROBE')
readme.write('Editable engineer wardrobe\nToggle Engineer_Control custom properties show_jacket_hoodie, show_cargo_pants, show_boots, show_belt_tools, show_glasses. Alternatively hide corresponding numbered collection. Complete original body remains underneath. Garments are independent meshes with editable subdivision and thickness modifiers. This is an unrigged source asset; no animation or cloth simulation is included. Original five-character scene was not overwritten.\n')
filepath=os.path.join(OUT,'engineer-modular-v1.blend')
bpy.data.libraries.write(filepath,{scene,readme},fake_user=True)
print('SAVED',filepath,'objects',len(scene.objects))
bpy.ops.render.render(scene=scene.name,write_still=True)
