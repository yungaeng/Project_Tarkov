"""Fresh body, working coverall and equipment; no existing mesh reuse."""
import bpy, bmesh, math, os, ast, json
from mathutils import Vector
ROOT=r'F:\Git Repository\Project_Tarkov'
OUT=os.path.join(ROOT,'Assets/ArtSource/Characters/FacilitiesEngineer/Fresh')
scene=bpy.context.scene
source=os.path.join(ROOT,'Tools/Characters/create_engineer_fresh_20261130.py')
tree=ast.parse(open(source,encoding='utf-8').read())
for st in tree.body:
    if isinstance(st,ast.FunctionDef):exec(compile(ast.Module(body=[st],type_ignores=[]),source,'exec'))
    elif isinstance(st,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PROFILE' for t in st.targets):exec(compile(ast.Module(body=[st],type_ignores=[]),source,'exec'))
bodycol=bpy.data.collections['01_NEW_BODY'];facecol=bpy.data.collections['02_NEW_FACE'];eyecol=bpy.data.collections['03_NEW_EYES'];garmentcol=bpy.data.collections['10_NEW_WORKSUIT'];pantscol=bpy.data.collections['11_NEW_CARGO'];bootcol=bpy.data.collections['12_NEW_BOOTS'];gearcol=bpy.data.collections['13_NEW_GEAR'];stagecol=bpy.data.collections['90_STUDIO'];refcol=bpy.data.collections['98_REFERENCES']
def material(n):return bpy.data.materials['Fresh / '+n]
skin=material('warm peach skin');charcoal=material('charcoal workwear');clothlight=material('cloth fold highlight');grey=material('hood cuffs reflective fabric');orange=material('safety orange');leather=material('brown leather');rubber=material('dark sole and glove palm');brass=material('brass hardware');paper=material('notebook')

# Fix facial surface continuity after the initial orthographic check.
for o in scene.objects:
    if o.type=='MESH' and o.name.startswith(('Fresh_Brow','Fresh_UpperLash','Fresh_LowerLid','Fresh_LashWing')):
        for v in o.data.vertices:v.co.y=face_y(v.co.x,v.co.z)-.0025
for s in [-1,1]:
    vv=[];n=32
    for rx,rz in [(.027,.0289),(.0315,.0335)]:
        for i in range(n):
            t=2*math.pi*i/n;x=s*.046+rx*math.cos(t);z=1.468+rz*math.sin(t)
            vv.append((x,face_y(x,z)-(.0016 if rx<.03 else .0002),z))
    o=mesh('Fresh_EyelidSkin.'+('L' if s>0 else 'R'),vv,[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],eyecol,skin,True);o['rigid_bone']='Head'

# Base body is separately editable beneath the removable wardrobe.
loft('Fresh_BaseTorso',[(0,.012,z,a,b) for z,a,b in [(.815,.091,.071),(.86,.116,.084),(.91,.112,.081),(.97,.085,.065),(1.025,.084,.061),(1.08,.095,.073),(1.14,.115,.086),(1.19,.129,.079),(1.235,.135,.067),(1.272,.10,.052),(1.295,.044,.039)]],bodycol,skin,20,smooth=True)
for s in [-1,1]:
    side='L' if s>0 else 'R'
    loft('Fresh_BaseLeg.'+side,[(s*x,y,z,a,b) for x,y,z,a,b in [(.061,.008,.874,.065,.079),(.07,.006,.82,.065,.084),(.074,-.003,.75,.061,.078),(.077,-.009,.68,.052,.066),(.078,-.012,.61,.042,.049),(.079,-.011,.565,.037,.042),(.079,-.008,.53,.037,.042),(.08,.005,.475,.046,.051),(.081,.014,.41,.045,.047),(.081,.019,.34,.037,.039),(.08,.017,.25,.028,.029),(.079,.012,.16,.022,.025),(.079,.008,.105,.025,.03)]],bodycol,skin,12,smooth=True)
    loft('Fresh_BaseFoot.'+side,[(s*.079,y,z,a,b) for y,z,a,b in [(.006,.105,.025,.03),(-.005,.065,.032,.044),(-.042,.04,.043,.074),(-.065,.024,.045,.094)]],bodycol,skin,12,smooth=True)
    arm=[(s*.126,.012,1.24,.047,.048),(s*.149,.01,1.205,.046,.046),(s*.176,.006,1.15,.037,.037),(s*.204,.002,1.094,.031,.031),(s*.219,-.002,1.063,.032,.031),(s*.228,-.005,1.038,.033,.033),(s*.246,-.008,.995,.03,.03),(s*.267,-.012,.946,.025,.026),(s*.285,-.016,.90,.020,.023),(s*.292,-.018,.878,.019,.022)]
    loft('Fresh_BaseArm.'+side,arm,bodycol,skin,12,direction=(s*.16,-.03,-.36),smooth=True)
    # Palm and articulated fingers face diagonally forward, readable in A-pose.
    palm=loft('Fresh_HandPalm.'+side,[(s*.291,-.018,.882,.02,.022),(s*.303,-.021,.856,.027,.014),(s*.31,-.023,.825,.032,.014),(s*.313,-.024,.807,.029,.012)],bodycol,skin,12)
    palm['hand_side']=side
    fingers=[('Index',.29,.807,.071,-.012),('Middle',.306,.802,.078,0),('Ring',.322,.806,.071,.008),('Pinky',.337,.816,.055,.013)]
    for name,x,z,length,spread in fingers:
        pts=[(s*x,-.024,z,.007,.009),(s*(x+spread*.35),-.026,z-length*.34,.0075,.008),(s*(x+spread*.7),-.03,z-length*.68,.0065,.007),(s*(x+spread),-.034,z-length,.004,.005)]
        ob=loft('Fresh_Finger_'+name+'.'+side,pts,bodycol,skin,8,direction=(s*spread,-.01,-length),smooth=True)
        ob['finger_name']=name;ob['hand_side']=side
        ob['finger_points']=[list(p[:3]) for p in pts]
    thumbpts=[(s*.282,-.026,.846,.012,.012),(s*.269,-.032,.825,.01,.011),(s*.26,-.038,.802,.009,.009),(s*.263,-.044,.786,.005,.006)]
    ob=loft('Fresh_Finger_Thumb.'+side,thumbpts,bodycol,skin,8,direction=(-s*.023,-.018,-.06),smooth=True);ob['finger_name']='Thumb';ob['hand_side']=side;ob['finger_points']=[list(p[:3]) for p in thumbpts]

# Workwear's broad angular silhouette is independent of the slim body underneath.
torso=loft('Fresh_WorkSuitTorso',[(0,.005,z,a,b) for z,a,b in [(.949,.118,.098),(.968,.12,.101),(1.005,.111,.098),(1.037,.12,.106),(1.079,.119,.12),(1.123,.132,.127),(1.171,.142,.125),(1.219,.151,.107),(1.25,.139,.085),(1.278,.092,.062),(1.294,.049,.047)]],garmentcol,charcoal,16,cap=False,fold=True)
for s in [-1,1]:
    side='L' if s>0 else 'R'
    loft('Fresh_WorkSleeve.'+side,[(s*.129,.009,1.242,.060,.059),(s*.155,.009,1.202,.061,.06),(s*.176,.006,1.158,.056,.055),(s*.194,.002,1.124,.062,.058),(s*.204,-.001,1.104,.055,.052),(s*.214,-.003,1.076,.061,.058),(s*.228,-.006,1.046,.05,.05)],garmentcol,charcoal,12,direction=(s*.1,-.015,-.2),cap=False,fold=True)
    loft('Fresh_RolledCuff.'+side,[(s*.217,-.003,1.075,.057,.058),(s*.22,-.004,1.069,.064,.063),(s*.235,-.007,1.035,.063,.061),(s*.237,-.008,1.03,.054,.051)],garmentcol,grey,12,direction=(s*.1,-.015,-.2),cap=False)
    box('Fresh_ChestPocket.'+side,(s*.073,-.126,1.145),(.077,.023,.092),garmentcol,charcoal,.004)
    box('Fresh_ChestFlap.'+side,(s*.073,-.142,1.187),(.08,.013,.025),garmentcol,clothlight,.002)
    box('Fresh_ChestOrange.'+side,(s*.072,-.151,1.187),(.022,.005,.007),garmentcol,orange)
    box('Fresh_UpperSleeveOrange.'+side,(s*.181,-.053,1.171),(.033,.008,.018),garmentcol,orange)
    tube('Fresh_HoodCord.'+side,[(s*.04,-.05,1.284),(s*.047,-.107,1.24),(s*.044,-.146,1.18)],.0024,garmentcol,grey)
    box('Fresh_CordTip.'+side,(s*.044,-.146,1.177),(.006,.006,.013),garmentcol,grey,.001)
    tube('Fresh_TorsoSideSeam.'+side,[(s*.096,-.065,.97),(s*.108,-.074,1.07),(s*.129,-.065,1.21)],.0009,garmentcol,clothlight,5)
# Integrated neckline: continuous hood geometry meets the collar at the nape.
tube('Fresh_HoodCollar',[(-.05,.018,1.294),(-.065,-.033,1.28),(-.057,-.084,1.258),(0,-.126,1.23),(.057,-.084,1.258),(.065,-.033,1.28),(.05,.018,1.294)],.012,garmentcol,grey,8)
hoodvs=[(-.05,.018,1.294),(.05,.018,1.294),(-.105,.066,1.266),(.105,.066,1.266),(-.10,.101,1.229),(.10,.101,1.229),(-.062,.125,1.187),(.062,.125,1.187),(0,.13,1.16),(0,.084,1.273),(0,.117,1.225)]
hood=mesh('Fresh_IntegratedHood',hoodvs,[(0,1,9),(0,9,2),(1,3,9),(2,9,10,4),(9,3,5,10),(4,10,6),(10,5,7),(6,10,8),(10,7,8)],garmentcol,grey)
mo=hood.modifiers.new('Actual hood fabric thickness','SOLIDIFY');mo.thickness=.003
tube('Fresh_HoodSeam',[(0,.02,1.294),(0,.087,1.274),(0,.12,1.225),(0,.133,1.16)],.0008,garmentcol,clothlight,5)
tube('Fresh_Zipper',[(0,-.1,.958),(0,-.108,1.04),(0,-.123,1.1),(0,-.13,1.17),(0,-.126,1.228)],.0016,garmentcol,leather,5)
box('Fresh_ZipperPull',(0,-.135,1.192),(.008,.004,.018),garmentcol,brass,.001)

loft('Fresh_TrouserYoke',[(0,.007,z,a,b) for z,a,b in [(.975,.12,.101),(.942,.137,.112),(.899,.15,.117),(.851,.154,.119),(.813,.139,.106)]],pantscol,charcoal,16,cap=False,fold=True)
for s in [-1,1]:
    side='L' if s>0 else 'R'
    pts=[(s*x,y,z,a,b) for x,y,z,a,b in [(.072,.008,.873,.081,.109),(.077,.001,.823,.083,.108),(.08,-.008,.767,.081,.102),(.08,-.015,.705,.075,.094),(.08,-.016,.652,.078,.092),(.08,-.012,.608,.065,.082),(.08,-.009,.566,.062,.077),(.08,-.003,.532,.069,.078),(.08,.003,.48,.073,.077),(.08,.012,.43,.064,.068),(.08,.014,.383,.07,.069),(.08,.016,.337,.059,.059),(.08,.014,.291,.063,.058),(.079,.01,.25,.055,.054),(.079,.007,.213,.058,.053),(.079,.005,.181,.051,.047),(.079,.003,.151,.047,.042)]]
    leg=loft('Fresh_CargoLeg.'+side,pts,pantscol,charcoal,12,cap=False,fold=True)
    # Selective triangulation gives varied planes rather than stacked cylindrical bands.
    bm=bmesh.new();bm.from_mesh(leg.data);faces=[f for f in bm.faces if f.index%3==0];bmesh.ops.triangulate(bm,faces=faces,quad_method='BEAUTY');bm.to_mesh(leg.data);bm.free()
    for label,z,x,y,w,h in [('Thigh',.748,.125,-.073,.074,.122),('Shin',.443,.108,-.058,.071,.084)]:
        box('Fresh_CargoPocket_'+label+'.'+side,(s*x,y,z),(w,.044,h),pantscol,charcoal,.006)
        box('Fresh_CargoFlap_'+label+'.'+side,(s*x,y-.028,z+h*.42),(w+.005,.014,.026),pantscol,clothlight,.002)
        box('Fresh_CargoTab_'+label+'.'+side,(s*x,y-.037,z+h*.39),(.026,.004,.008),pantscol,orange)
    box('Fresh_RearPocket.'+side,(s*.073,.122,.875),(.081,.019,.077),pantscol,charcoal,.004)
    box('Fresh_RearFlap.'+side,(s*.073,.135,.906),(.084,.011,.02),pantscol,clothlight,.002)
    box('Fresh_RearTab.'+side,(s*.073,.142,.906),(.025,.004,.008),pantscol,orange)
    loft('Fresh_KneeReflector.'+side,[(s*.08,-.011,z,.072,.091) for z in [.594,.607]],pantscol,grey,12,cap=False)
    # Low-poly boots, with an uninterrupted sole-to-upper contact.
    box('Fresh_BootSole.'+side,(s*.079,-.051,.025),(.12,.237,.043),bootcol,rubber,.009)
    box('Fresh_BootToe.'+side,(s*.079,-.095,.067),(.113,.147,.065),bootcol,leather,.016)
    loft('Fresh_BootUpper.'+side,[(s*.079,y,z,a,b) for y,z,a,b in [(-.012,.05,.056,.091),(-.009,.087,.052,.072),(-.003,.12,.05,.053),(.002,.16,.046,.046),(.003,.178,.045,.045)]],bootcol,leather,12)
    box('Fresh_BootTongue.'+side,(s*.079,-.059,.132),(.047,.015,.1),bootcol,clothlight,.003)
    box('Fresh_BootOrangeTongue.'+side,(s*.079,-.07,.172),(.022,.006,.028),bootcol,orange,.001)
    box('Fresh_BootRearPull.'+side,(s*.079,.044,.174),(.018,.007,.041),bootcol,orange,.001)
    for j in range(5):
        z=.091+j*.014;y=-.083+j*.003
        tube('Fresh_BootLace.'+side+'.'+str(j),[(s*.079-.024,y,z+.009),(s*.079+.024,y-.002,z)],.0015,bootcol,grey,5)
    for dx in [-.039,0,.039]:
        for y in [-.141,-.095,-.02,.041]:box('Fresh_BootTread.'+side,(s*.079+dx,y,.008),(.027,.027,.014),bootcol,rubber)

# Belt and asymmetric utility equipment follow the reference's own left/right.
loft('Fresh_Belt',[(0,.006,z,.126,.111) for z in [.952,.983]],gearcol,leather,20,cap=False)
box('Fresh_Buckle',(0,-.114,.967),(.047,.014,.031),gearcol,brass,.003)
box('Fresh_BuckleInset',(0,-.123,.967),(.034,.003,.019),gearcol,leather)
for x in [-.103,-.057,.057,.103]:box('Fresh_BeltLoop.'+str(x),(x,-.07,.968),(.013,.014,.048),gearcol,leather)
box('Fresh_NotebookPouch.L',(.147,-.063,.87),(.079,.056,.095),gearcol,leather,.005)
box('Fresh_PouchFlap.L',(.147,-.097,.906),(.084,.013,.027),gearcol,leather,.002)
box('Fresh_PouchSnap.L',(.147,-.106,.905),(.014,.004,.008),gearcol,brass)
box('Fresh_Notebook.L',(.141,-.056,.942),(.044,.021,.076),gearcol,paper,.001)
box('Fresh_ToolPencil.L',(.174,-.059,.939),(.009,.009,.078),gearcol,orange,.001)
ring('Fresh_KeyRing.L',(.083,-.123,.926),.018,.0021,gearcol,brass)
for j in range(3):
    x=.073+j*.01;z=.894-j*.005
    ring('Fresh_KeyHead.'+str(j),(x,-.129,z),.0055,.0015,gearcol,brass,12)
    box('Fresh_KeyStem.'+str(j),(x,-.129,z-.02),(.004,.004,.028),gearcol,brass)
    box('Fresh_KeyTooth.'+str(j),(x+.004,-.129,z-.029),(.008,.004,.005),gearcol,brass)
box('Fresh_SpareGlovePalm.R',(-.158,-.065,.88),(.056,.023,.064),gearcol,orange,.004)
box('Fresh_SpareGloveStrap.R',(-.158,-.079,.908),(.06,.007,.012),gearcol,leather)
for j in range(4):box('Fresh_SpareGloveFinger.R.'+str(j),(-.18+j*.014,-.065,.833-abs(j-1.5)*.003),(.012,.023,.049),gearcol,orange,.003)
box('Fresh_SpareGloveThumb.R',(-.123,-.071,.862),(.017,.023,.041),gearcol,orange,.003)

# Separate wearable glove copies retain all finger segments for animation.
for src in list(bodycol.objects):
    if src.name.startswith(('Fresh_HandPalm','Fresh_Finger_')):
        ob=src.copy();ob.data=src.data.copy();gearcol.objects.link(ob);ob.name=src.name.replace('Fresh_','Fresh_Glove_')
        ob.data.materials.clear();ob.data.materials.append(orange);ob.data.materials.append(rubber)
        for v in ob.data.vertices:v.co += v.normal*.0012
        for f in ob.data.polygons:
            if f.normal.y<-.2 or f.center.z<.768:f.material_index=1
for s in [-1,1]:loft('Fresh_WristStrap.'+('L' if s>0 else 'R'),[(s*.292,-.018,z,.024,.027) for z in [.878,.893]],gearcol,leather,10,cap=False)

# Glasses remain optional so the new facial proportions can be examined clearly.
glassescol=col('14_REMOVABLE_GLASSES')
for s in [-1,1]:
    ring('Fresh_GlassesRim.'+str(s),(s*.046,-.121,1.466),.035,.0013,glassescol,rubber,32)
    tube('Fresh_GlassesTemple.'+str(s),[(s*.08,-.12,1.474),(s*.102,-.05,1.483),(s*.111,.008,1.467)],.0013,glassescol,rubber,5)
tube('Fresh_GlassesBridge',[(-.011,-.122,1.468),(0,-.129,1.474),(.011,-.122,1.468)],.0013,glassescol,rubber,5)
glassescol.hide_render=True;glassescol.hide_viewport=True

for name,file in [('Head','bald-head-20261130.png'),('Turnaround','orthographic-turnaround-20261130.png'),('Back','costume-back-20261130.png')]:
    im=bpy.data.images.load(os.path.join(ROOT,'output/character-blueprints',file),check_existing=True);im.pack()
    o=bpy.data.objects.new('Fresh_REF_'+name,None);refcol.objects.link(o);o.empty_display_type='IMAGE';o.data=im;o.empty_display_size=1.8;o.hide_render=True;o.hide_set(True)
scene.camera=bpy.data.objects['FreshCamera_Front'];scene.render.resolution_x=900;scene.render.resolution_y=1100
scene['scope']='New face, body, integrated-hood work suit, cargo pants, gloves, boots, utility gear; no hair in this pass.'
scene['reference_hair_status']='Excluded per user instruction; hair animation remains deferred.'
scene['reference_body_height_m']=1.61
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'engineer-fresh-v1.blend'))
print('FRESH_BODY_AND_OUTFIT_SAVED')
