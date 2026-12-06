"""Blender background authoring: four-view-guided low-poly adult base mannequins.

Separate output; never changes accepted SixHead assets or runtime files.
Reference silhouettes constrain a section loft; limbs are merged with voxel union.
The mismatched arm poses and obscuring hair in the sheets require anatomical priors.
"""
import bpy, math, json, numpy as np, bmesh
from pathlib import Path
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive'
OUT.mkdir(parents=True,exist_ok=True)
REF=ROOT/'output/character_turnarounds'
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
S=bpy.context.scene
S.render.engine='CYCLES'; S.cycles.samples=24
S.cycles.use_denoising=True
S.cycles.samples=12
S.render.resolution_x=2000; S.render.resolution_y=1100; S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
S.world.color=(.18,.18,.18)
S.view_settings.view_transform='AgX'

def material(name,color):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value=(*color,1); p.inputs['Roughness'].default_value=.76
    return m

def mesh(name,verts,faces,mat):
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.update()
    ob=bpy.data.objects.new(name,me); S.collection.objects.link(ob)
    if mat:me.materials.append(mat)
    return ob

def loft(name,sections,n,mat):
    # Horizontal ellipses (z, x, y, half-width, front-depth, rear-depth).
    vs=[]; fs=[]
    for z,x,y,w,f,b in sections:
        for j in range(n):
            t=2*math.pi*j/n; q=math.sin(t)
            vs.append((x+w*math.cos(t),y+q*(b if q>0 else f),z))
    for k in range(len(sections)-1):
        for j in range(n):
            a=k*n+j; c=k*n+(j+1)%n
            fs.append((a,c,c+n,a+n))
    fs.extend([tuple(reversed(range(n))),tuple((len(sections)-1)*n+j for j in range(n))])
    return mesh(name,vs,fs,mat)

def tube(name,sections,n,mat):
    # sections: position, transverse radius, depth radius; follows arbitrary curves.
    vs=[]; fs=[]
    for k,(pos,r,d) in enumerate(sections):
        p=Vector(pos)
        tangent=Vector(sections[min(k+1,len(sections)-1)][0])-Vector(sections[max(k-1,0)][0])
        tangent.normalize(); side=tangent.cross(Vector((0,1,0)))
        if side.length<.1:side=tangent.cross(Vector((1,0,0)))
        side.normalize(); depth=tangent.cross(side).normalized()
        for j in range(n):
            t=2*math.pi*j/n; vs.append(tuple(p+side*(r*math.cos(t))+depth*(d*math.sin(t))))
    for k in range(len(sections)-1):
        for j in range(n):
            a=k*n+j;c=k*n+(j+1)%n;fs.append((a,c,c+n,a+n))
    fs.extend([tuple(reversed(range(n))),tuple((len(sections)-1)*n+j for j in range(n))])
    return mesh(name,vs,fs,mat)

def ellipsoid(name,pos,scale,mat,segments=20,rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=rings,location=pos)
    ob=bpy.context.object;ob.name=name
    for v in ob.data.vertices:
        v.co.x*=scale[0];v.co.y*=scale[1];v.co.z*=scale[2]
    ob.data.materials.append(mat);return ob

def join(obs,name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:o.select_set(True)
    bpy.context.view_layer.objects.active=obs[0];bpy.ops.object.join();ob=obs[0];ob.name=name
    return ob

def clean(ob):
    bm=bmesh.new();bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    bm.to_mesh(ob.data);bm.free();ob.data.update()

def fit_reference(filename):
    im=bpy.data.images.load(str(REF/filename),check_existing=True)
    w,h=im.size; arr=np.array(im.pixels[:],dtype=np.float32).reshape(h,w,4)[::-1]
    mask=(arr[:,:,3]>.8)&(arr[:,:,:3].mean(axis=2)>.45)
    # Front/rear samples use the nearest centre interval, excluding detached arms.
    bounds=[(0,500),(500,745),(745,1235),(1235,w)]
    samples=[]
    for a,b in bounds:
        m=mask[:,a:b]; ys,xs=np.where(m[60:1000]); ys+=60
        samples.append({'x0':a,'x1':b,'pixel_bounds':[int(xs.min()+a),int(ys.min()),int(xs.max()+a),int(ys.max())]})
    return im,mask,samples

def reference_width(mask,z,center=260,limits=(0,500)):
    row=int(980-z/1.8*900)
    vals=[]
    for rr in range(max(0,row-3),min(1024,row+4)):
        xs=np.flatnonzero(mask[rr,limits[0]:limits[1]])+limits[0]
        if len(xs)<4:continue
        # Fill topology-line gaps, split at genuine silhouette gaps.
        groups=np.split(xs,np.where(np.diff(xs)>13)[0]+1)
        g=min(groups,key=lambda g:abs((g[0]+g[-1])/2-center))
        if len(g)>8:vals.append((g[-1]-g[0])/2/500*1.0)
    return float(np.median(vals)) if vals else None

configs=[
 ('Engineer','01_engineer.png',True,1.70,(.67,.46,.34),(.025,.021,.027),'long'),
 ('Trainer','02_trainer.png',True,1.79,(.53,.31,.17),(.27,.105,.035),'pony'),
 ('Merchant','03_merchant.png',False,1.86,(.64,.40,.24),(.82,.55,.13),'spiky'),
 ('Medic','04_medic.png',True,1.67,(.86,.65,.53),(.80,.68,.54),'bob'),
 ('Survivor','05_survivor.png',False,1.82,(.62,.43,.32),(.025,.022,.021),'short')]
records=[]; chars=[]; refs=bpy.data.collections.new('REFERENCE_PLANES_4_VIEW');S.collection.children.link(refs)
refs.hide_render=True

for idx,(name,filename,female,height,skincolor,haircolor,style) in enumerate(configs):
    skin=material(name+'.Skin',skincolor);hairmat=material(name+'.Hair',haircolor)
    im,mask,refinfo=fit_reference(filename)
    athletic=1.12 if name=='Trainer' else 1
    shoulder=(.205 if female else .245)*athletic
    waist=.118 if female else .155; hip=.177 if female else .173
    # Orthographic section correspondences, normalized to the sheet's 1.8m body.
    sections=[(.77,0,0,.10,.087,.092),(.85,0,0,hip,.11,.122),(.94,0,.003,hip*1.02,.107,.115),
      (1.02,0,0,hip*.91,.093,.103),(1.10,0,0,waist,.082,.088),(1.18,0,0,waist*1.09,.087,.092),
      (1.26,0,0,.157 if female else .181,.112 if female else .111,.097),
      (1.34,0,0,.172 if female else .207,.126 if female else .115,.102),
      (1.40,0,0,shoulder*.92,.102,.096),(1.45,0,0,shoulder,.081,.08),
      (1.48,0,0,shoulder*.75,.07,.07),(1.51,0,0,.07,.062,.063)]
    # Conservative image fitting: retain anatomical priors where hair/arms obscure contour.
    fitted=[]
    for z,x,y,w,f,b in sections:
        fw=reference_width(mask,z)
        rw=reference_width(mask,z,970,(745,1235))
        measured=np.mean([q for q in [fw,rw] if q]) if fw or rw else None
        ratio=max(.88,min(1.12,measured/w)) if measured else 1
        left=reference_width(mask,z,620,(500,745))
        right=reference_width(mask,z,1360,(1235,1536))
        measured_depth=np.mean([q for q in [left,right] if q]) if left or right else None
        dr=max(.88,min(1.12,measured_depth/((f+b)/2))) if measured_depth else 1
        fitted.append((z,x,y,w*(.5+.5*ratio),f*(.5+.5*dr),b*(.5+.5*dr)))
    parts=[loft(name+'.Torso',fitted,32,skin)]
    parts.append(loft(name+'.Neck',[(1.46,0,0,.068,.063,.064),(1.53,0,0,.059,.057,.06),(1.59,0,.005,.064,.064,.068)],20,skin))
    # Adult stylized blank head, with jaw/cheek planes but no eyes, mouth or eyebrows.
    head=[(1.55,0,-.019,.034,.044,.047),(1.57,0,-.005,.066,.074,.063),
      (1.61,0,0,.087,.087,.085),(1.65,0,.005,.100,.091,.098),
      (1.70,0,.009,.106,.092,.105),(1.75,0,.013,.103,.09,.104),
      (1.79,0,.014,.085,.073,.087),(1.815,0,.014,.048,.041,.052),(1.825,0,.014,.006,.007,.008)]
    parts.append(loft(name+'.Head',head,32,skin))
    # Nose is structural volume only; no facial marks.
    parts.append(mesh(name+'.Nose',[(-.013,-.083,1.704),(.013,-.083,1.704),(-.017,-.111,1.655),(.017,-.111,1.655),(0,-.14,1.656),(0,-.09,1.635)],[(0,1,4),(0,4,2),(1,3,4),(2,4,5),(4,3,5),(0,2,5),(0,5,1),(1,5,3)],skin))
    for sign in [-1,1]:
        parts.append(ellipsoid(name+'.Ear',(sign*.104,.005,1.673),(.019,.022,.038),skin,12,8))
        # Legs with thigh, kneecap, calf, ankle landmarks.
        leg=[(.88,sign*.090,.006,.087,.098,.102),(.82,sign*.103,.007,.09,.101,.106),
          (.73,sign*.112,.005,.084,.089,.093),(.62,sign*.118,-.003,.065,.073,.073),
          (.51,sign*.121,-.012,.048,.055,.053),(.47,sign*.121,-.011,.047,.058,.051),
          (.42,sign*.123,.005,.052,.052,.063),(.34,sign*.125,.017,.057,.051,.064),
          (.24,sign*.128,.012,.043,.043,.051),(.13,sign*.131,.005,.029,.032,.036),(.075,sign*.131,0,.029,.034,.037)]
        if not female:leg=[(z,x,y,w*1.05,f*1.03,b*1.03) for z,x,y,w,f,b in leg]
        parts.append(loft(name+'.Leg',leg,20,skin))
        parts.append(loft(name+'.Foot',[(.025,sign*.131,-.059,.041,.103,.105),(.055,sign*.131,-.058,.045,.105,.105),(.087,sign*.131,-.015,.037,.057,.061),(.13,sign*.131,.004,.027,.033,.036)],16,skin))
        sx=shoulder*.96
        # Arm A-pose, four-view sheets have different side-view poses; this is reconciled here.
        arm=[((sign*sx,0,1.437),.069*athletic,.071),((sign*(sx+.055),0,1.37),.063*athletic,.066),
          ((sign*(sx+.105),0,1.27),.049*athletic,.052),((sign*(sx+.15),-.002,1.18),.039,.042),
          ((sign*(sx+.16),-.002,1.155),.038,.041),((sign*(sx+.20),-.01,1.07),.039*athletic,.04),
          ((sign*(sx+.235),-.015,.99),.027,.029),((sign*(sx+.245),-.015,.965),.025,.026)]
        parts.append(tube(name+'.Arm',arm,16,skin))
        parts.append(ellipsoid(name+'.Deltoid',(sign*sx,0,1.431),(.071*athletic,.072,.077),skin,16,10))
        hx=sign*(sx+.26)
        parts.append(tube(name+'.Palm',[((sign*(sx+.24),-.015,.98),.027,.023),((hx,-.019,.928),.034,.021),((hx+sign*.012,-.019,.885),.029,.018)],12,skin))
        for fi in range(4):
            fx=hx+sign*((fi-1.5)*.018+.012);length=[.067,.079,.074,.057][fi]
            parts.append(tube(name+'.Finger',[((fx,-.018,.899),.010,.010),((fx+sign*.009,-.025,.899-length*.53),.009,.009),((fx+sign*.014,-.032,.899-length),.006,.007)],8,skin))
        parts.append(tube(name+'.Thumb',[((hx-sign*.026,-.018,.949),.016,.014),((hx-sign*.043,-.037,.922),.013,.012),((hx-sign*.050,-.047,.899),.009,.009)],8,skin))
    body=join(parts,name+'.Body');clean(body)
    bpy.context.view_layer.objects.active=body
    # A genuine geometric union, rather than overlapping disconnected parts.
    mod=body.modifiers.new('Union_body_sections','REMESH');mod.mode='VOXEL';mod.voxel_size=.009;mod.use_smooth_shade=False
    bpy.ops.object.modifier_apply(modifier=mod.name)
    sm=body.modifiers.new('Relax_seams','SMOOTH');sm.factor=.7;sm.iterations=4;bpy.ops.object.modifier_apply(modifier=sm.name)
    dec=body.modifiers.new('Low_polygon_budget','DECIMATE');dec.ratio=min(1,6100/max(1,len(body.data.vertices)))
    bpy.ops.object.modifier_apply(modifier=dec.name);clean(body)
    # Hair shell follows the head; angular solid locks carry silhouette, no alpha cards.
    hair=[];vs=[];fs=[];N=32;R=9
    for k in range(R):
        for j in range(N):
            t=2*math.pi*j/N
            back=(math.sin(t)+1)/2
            edge=1.19+back*.77
            if style=='bob':edge+=.18
            ph=.025+(edge-.025)*k/(R-1)
            vs.append((.115*math.sin(ph)*math.cos(t),.014+.119*math.sin(ph)*math.sin(t),1.703+.139*math.cos(ph)))
    for k in range(R-1):
        for j in range(N):a=k*N+j;c=k*N+(j+1)%N;fs.append((a,c,c+N,a+N))
    cap=mesh(name+'.HairCap',vs,fs,hairmat);hair.append(cap)
    # Broad tapered wedge locks, kept as solid polygon strands.
    def lock(label,points,widths,depths=None):
        depths=depths or [w*.48 for w in widths]
        hair.append(tube(name+'.'+label,[(p,w,d) for p,w,d in zip(points,widths,depths)],6,hairmat))
    for j in range(7):
        x=(j-3)*.029
        lock('Fringe',[(x,.0,1.834-abs(x)*.48),(x*.92-.01,-.081,1.784-abs(x)*.15),(x*.82-.022,-.108,1.733-abs(j-3)*.005)], [.033,.029,.001],[.015,.016,.001])
    if style=='long':
        for j in range(13):
            t=math.pi*(j/12);x=.10*math.cos(t);y=.055+.075*math.sin(t)
            wave=.020*math.sin(j*2.2)
            lock('LongLock',[(x,y,1.79),(x*1.17,y+.025,1.64),(x*1.45+wave,y+.028,1.43),(x*1.7-wave,y+.03,1.25),(x*1.5,y+.01,1.10+.08*math.sin(j*1.7))],[.035,.035,.031,.028,.001])
        for sign in [-1,1]:lock('Temple',[(sign*.09,-.04,1.78),(sign*.117,-.065,1.65),(sign*.139,-.022,1.46),(sign*.13,.01,1.31)],[.026,.025,.021,.001])
    elif style=='pony':
        hair.append(ellipsoid(name+'.PonyRoot',(0,.108,1.80),(.049,.047,.051),hairmat,12,8))
        for j in range(7):
            a=2*math.pi*j/7
            dx=.038*math.cos(a);dy=.025*math.sin(a)
            lock('PonyLock',[(dx,.108+dy,1.81),(dx+.024,.19+dy,1.77),(dx+.045,.24+dy,1.61),(dx+.01,.23+dy,1.46),(dx-.03,.20+dy,1.37+.04*math.cos(a))],[.03,.034,.032,.025,.001])
        for sign in [-1,1]:lock('SideFringe',[(sign*.092,-.03,1.79),(sign*.111,-.07,1.70),(sign*.11,-.075,1.61)],[.026,.024,.001])
    elif style=='bob':
        for j in range(13):
            t=math.pi*j/12; x=.105*math.cos(t);y=.018+.103*math.sin(t)
            lock('BobLock',[(x,y,1.76),(x*1.11,y*1.04,1.65),(x*1.05,y*.98,1.57),(x*.93,y*.91,1.55+.02*math.sin(j))],[.035,.033,.03,.002])
        for sign in [-1,1]:lock('BobSide',[(sign*.096,-.025,1.77),(sign*.12,-.05,1.66),(sign*.108,-.055,1.56)],[.032,.034,.001])
    else:
        count=22 if style=='spiky' else 15
        for j in range(count):
            t=j*2.39996;rr=.035+.055*((j%4)/3)
            x=rr*math.cos(t);y=.015+rr*math.sin(t);zz=1.80+.018*(1-rr/.09)
            length=.070 if style=='spiky' else .042
            lock('CropSpike',[(x,y,zz),(x+.02*math.cos(t),y+.02*math.sin(t),zz+.012),(x+length*math.cos(t),y+length*.7*math.sin(t),zz+.035)],[.028,.026,.001])
    hair=join(hair,name+'.Hair');clean(hair)
    sol=hair.modifiers.new('Cap_thickness','SOLIDIFY');sol.thickness=.004
    bpy.context.view_layer.objects.active=hair;bpy.ops.object.modifier_apply(modifier=sol.name)
    # All parts already closed except cap; solidify also makes internal lock faces, still within budget.
    for ob in [body,hair]:
        for v in ob.data.vertices:v.co*=height/1.8
        ob.location.x=(idx-2)*1.2
        ob['character']=name;ob['reference_sheet']=filename
        ob['projection_method']='four orthographic silhouette-guided loft and voxel union; hair anatomical prior'
    # Reference empties: actual image quarters, oriented orthogonally in their own collection.
    for vi,((a,b),ang) in enumerate(zip([(0,500),(500,745),(745,1235),(1235,1536)],[0,math.pi/2,math.pi,-math.pi/2])):
        crop=bpy.data.images.new(name+f'.View{vi}',width=b-a,height=1024,alpha=True)
        source=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)
        crop.pixels.foreach_set(source[:,a:b,:].ravel());crop.pack()
        e=bpy.data.objects.new(name+'.Reference.'+['Front','Left','Back','Right'][vi],None);refs.objects.link(e)
        e.empty_display_type='IMAGE';e.data=crop;e.empty_display_size=height*1024/930
        e.rotation_euler=(math.pi/2,0,ang);e.location=((idx-2)*1.2,0,height/2)
        e.color=(1,1,1,.2);e.hide_render=True;e.hide_set(True)
    chars.append((body,hair));records.append({'name':name,'height_m':height,'body_vertices':len(body.data.vertices),'hair_vertices':len(hair.data.vertices),'total_vertices':len(body.data.vertices)+len(hair.data.vertices),'reference_views':refinfo})
    print('BUILT',records[-1],flush=True)

# Studio, simple neutral environment. Material colors only; no image texture nodes on characters.
floor=material('Studio',(.12,.15,.19))
bpy.ops.mesh.primitive_plane_add(size=200);plane=bpy.context.object;plane.name='StudioFloor';plane.data.materials.append(floor)
def aim(ob,point):ob.rotation_euler=(Vector(point)-ob.location).to_track_quat('-Z','Y').to_euler()
for name,loc,power,size in [('Key',(-3,-4,6),360,5),('Fill',(4,-2,3),180,4),('Rim',(0,3,5),400,4)]:
    ld=bpy.data.lights.new(name,'AREA');ld.energy=power;ld.shape='DISK';ld.size=size
    ob=bpy.data.objects.new(name,ld);S.collection.objects.link(ob);ob.location=loc;aim(ob,(0,0,.9))
bpy.ops.object.camera_add(location=(3,-10,3));cam=bpy.context.object;cam.name='ReviewCamera';cam.data.type='ORTHO';cam.data.ortho_scale=6.5;S.camera=cam
def render(name,loc,target,scale=6.5):
    cam.location=loc;aim(cam,target);cam.data.ortho_scale=scale;S.render.filepath=str(OUT/name);bpy.ops.render.render(write_still=True)
refs.hide_viewport=True
cam.location=(3,-10,3);aim(cam,(0,0,.95));cam.data.ortho_scale=6.5
for ob in bpy.context.selected_objects:ob.select_set(False)
chars[0][0].select_set(True);bpy.context.view_layer.objects.active=chars[0][0]
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'projected-five.blend'))
render('lineup-three-quarter.png',(2.6,-10,3.0),(0,0,.96),6.4)
for label,loc in [('front',(0,-10,1)),('rear',(0,10,1))]:render('lineup-'+label+'.png',loc,(0,0,.96),6.4)
# Individual four-view contact sheets use the actual saved geometry and consistent camera.
for idx,((body,hair),rec) in enumerate(zip(chars,records)):
    x=body.location.x
    for j,(label,delta) in enumerate([('front',(0,-6,0)),('left',(-6,0,0)),('rear',(0,6,0)),('right',(6,0,0))]):
        for ii,pair in enumerate(chars):
            for ob in pair:ob.hide_render=ii!=idx
        S.render.resolution_x=700;S.render.resolution_y=1000
        render(rec['name'].lower()+'-'+label+'.png',(x+delta[0],delta[1],.95),(x,0,.95),2.1)
    for pair in chars:
        for ob in pair:ob.hide_render=False
S.render.resolution_x=2000;S.render.resolution_y=1100
cam.location=(2.6,-10,3);aim(cam,(0,0,.96));cam.data.ortho_scale=6.4
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'projected-five.blend'))
for (body,hair),rec in zip(chars,records):
    bm=bmesh.new();bm.from_mesh(body.data)
    rec['body_boundary_edges']=sum(e.is_boundary for e in bm.edges)
    rec['body_nonmanifold_edges']=sum(not e.is_manifold for e in bm.edges);bm.free()
    rec['triangles']=sum(len(p.vertices)-2 for ob in [body,hair] for p in ob.data.polygons)
    rec['image_texture_nodes']=sum(n.type=='TEX_IMAGE' for ob in [body,hair] for m in ob.data.materials for n in m.node_tree.nodes)
    assert rec['total_vertices']<10000,rec
(OUT/'mesh-audit.json').write_text(json.dumps({'characters':records,'limitations':['Silhouette-guided draft, not exact image reconstruction.','Side-view arm poses in sheets differ from A-pose; anatomical priors reconcile them.','Not rigged. No UV textures. Facial features intentionally omitted.','Hair uses separate solid polygon clumps.']},indent=2),encoding='utf-8')
print('DONE',flush=True)
