"""Author an exterior-only K2 reference prop in Blender. No game files are replaced.

Run: blender --background --python Tools/Weapons/create_k2_reference.py
The editable source and review renders precede the skill's human Form approval.
"""
import bpy
import bmesh
import math
import json
import shutil
import hashlib
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'Assets/ArtSource/Weapons/K2'
OUT.mkdir(parents=True, exist_ok=True)
for folder in ('references', 'renders', 'review'):
    (OUT / folder).mkdir(exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1

def material(name, color, metal, rough):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    n = m.node_tree.nodes
    p = n.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    noise = n.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 220
    noise.inputs['Detail'].default_value = 2
    bump = n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .12
    bump.inputs['Distance'].default_value = .00012
    m.node_tree.links.new(noise.outputs['Fac'], bump.inputs['Height'])
    m.node_tree.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    return m

steel = material('Parkerized charcoal steel', (.055, .063, .068), .8, .42)
receiver = material('Receiver dark phosphate', (.077, .083, .086), .72, .46)
polymer = material('Black molded polymer', (.009, .012, .015), .02, .56)
edge = material('Oiled edge metal', (.105, .117, .12), .85, .32)
rubber = material('Buttpad rubber', (.012, .015, .017), 0, .78)
recess = material('Recess shadow', (.008, .011, .013), .25, .6)
magmat = material('Magazine graphite finish', (.065, .074, .079), .7, .49)

def empty(name, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    scene.collection.objects.link(o)
    o.location = loc
    o.empty_display_size = .035
    return o

rig = empty('K2_ROOT')
body = empty('K2_BODY')
body.parent = rig
mag = empty('K2_MAGAZINE', (-.025, 0, -.028))
mag.parent = rig
socket = empty('MagazineSocket', tuple(mag.location))
socket.parent = body
socket['purpose'] = 'Magazine insertion anchor; +Z inserts, -Z removes'
mag['separable'] = True
mag['pivot'] = 'Top insertion center'
mag['removal_axis'] = '-Z'
body['purpose'] = 'Exterior game prop; no internal mechanism'

def mesh(name, verts, faces, mat, parent=body, bevel=.001):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    o = bpy.data.objects.new(name, data)
    scene.collection.objects.link(o)
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
        # Geometry coordinates are authored in assembly space; preserve insertion pivot.
        if parent == mag:
            o.location = -mag.location
    if bevel:
        b = o.modifiers.new('Small manufactured edge radii', 'BEVEL')
        b.width = bevel
        b.segments = 3
        b.limit_method = 'ANGLE'
        n = o.modifiers.new('Weighted corner normals', 'WEIGHTED_NORMAL')
        n.keep_sharp = True
    return o

def profile(name, points, width, mat, parent=body, bevel=.001):
    vs = [(x, y, z) for y in (-width/2, width/2) for x, z in points]
    k = len(points)
    fs = [tuple(range(k-1, -1, -1)), tuple(range(k, k*2))]
    fs += [(i, (i+1)%k, (i+1)%k+k, i+k) for i in range(k)]
    return mesh(name, vs, fs, mat, parent, bevel)

def box(name, loc, size, mat, parent=body, bevel=.001):
    x, y, z = loc
    a, b, c = (v/2 for v in size)
    vs = [(x+i*a, y+j*b, z+k*c) for i,j,k in
          [(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]]
    return mesh(name, vs, [(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)], mat, parent, bevel)

def cylinder(name, a, b, radius, mat, parent=body, vertices=32):
    av, bv = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=(bv-av).length, location=(av+bv)/2)
    o = bpy.context.object
    o.name = name
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = Vector((0,0,1)).rotation_difference(bv-av)
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
        if parent == mag:
            o.location -= mag.location
    bmod = o.modifiers.new('Edge bevel', 'BEVEL')
    bmod.width = .0005
    bmod.segments = 2
    for p in o.data.polygons:
        p.use_smooth = len(p.vertices) == 4
    return o

def tube(name, points, radius, mat, parent=body, sides=10, closed=False):
    pts = [Vector(p) for p in points]
    vs = []
    for i,p in enumerate(pts):
        tangent = pts[(i+1)%len(pts)]-pts[i-1] if closed else pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]
        tangent.normalize()
        normal = tangent.cross(Vector((0,1,0)))
        if normal.length < .1:
            normal = tangent.cross(Vector((1,0,0)))
        normal.normalize()
        other = tangent.cross(normal).normalized()
        vs += [tuple(p + radius*(normal*math.cos(j*math.tau/sides)+other*math.sin(j*math.tau/sides))) for j in range(sides)]
    fs = []
    for i in range(len(pts) if closed else len(pts)-1):
        for j in range(sides):
            fs.append((i*sides+j,i*sides+(j+1)%sides,((i+1)%len(pts))*sides+(j+1)%sides,((i+1)%len(pts))*sides+j))
    if not closed:
        fs += [tuple(range(sides-1,-1,-1)),tuple((len(pts)-1)*sides+j for j in range(sides))]
    o = mesh(name, vs, fs, mat, parent, 0)
    for p in o.data.polygons:
        p.use_smooth = True
    return o

def oval_ring(name, center, rx, rz, radius, mat, parent=body):
    x,y,z = center
    return tube(name, [(x+rx*math.cos(t),y,z+rz*math.sin(t)) for t in [i*math.tau/48 for i in range(48)]],radius,mat,parent,closed=True)

# Proportions traced visually from the two supplied side photographs.
profile('Upper_receiver', [(-.205,.036),(-.199,.09),(-.13,.094),(-.115,.115),(-.085,.116),(-.065,.09),(.067,.09),(.073,.031),(.038,.018),(-.135,.018)], .043, receiver, bevel=.0022)
profile('Lower_receiver', [(-.195,.034),(.067,.032),(.059,-.025),(-.025,-.043),(-.093,-.028),(-.134,-.035),(-.19,-.005)], .039, receiver, bevel=.0017)
box('Receiver_top_cover',(-.055,0,.088),(.196,.033,.011),steel,bevel=.002)
for sign in (-1,1):
    y = sign*.023
    profile('Receiver_reinforcing_ridge', [(-.185,.039),(.055,.039),(.058,.046),(-.18,.05)],.002,steel).location.y = y
    for x,z in ((-.17,.027),(-.074,.009),(.037,.019)):
        cylinder('Receiver_cross_pin',(x,y,z),(x,y+sign*.0018,z),.0042,edge,vertices=20)
        cylinder('Pin_recess',(x,y+sign*.0019,z),(x,y+sign*.0021,z),.0018,recess,vertices=16)
    # Simple plate seams and receiver controls, on both sides where appropriate.
    box('Upper_seam',(-.061,y,.073),(.19,.001,.0015),recess,bevel=.0003)
    cylinder('Selector_axle',(-.138,y,.012),(-.138,y+sign*.004,.012),.008,steel)
    lever = box('Selector_lever',(-.122,y+sign*.005,.017),(.033,.004,.006),edge,bevel=.0015)
    lever.rotation_euler.y = -.12

# Right-side ejection-port representation and charging handle.
box('Ejection_port_recess',(-.007,.0235,.059),(.083,.002,.019),recess)
box('Port_inner_face',(-.007,.0247,.058),(.074,.001,.012),steel)
cylinder('Charging_handle_stem',(-.055,.022,.064),(-.055,.046,.064),.004,steel)
box('Charging_handle_knob',(-.055,.049,.064),(.024,.01,.012),polymer,bevel=.002)
box('Bolt_catch',(-.077,-.026,.025),(.013,.008,.022),steel)
for z in (.02,.025,.03):
    box('Bolt_catch_serration',(-.077,-.0305,z),(.01,.001,.001),edge,bevel=.0002)

# Stock: tapered molded solid with the characteristic low heel and slim wrist.
stock_sections = [(-.49,.039,-.089,.032),(-.476,.046,-.089,.035),(-.405,.034,-.055,.031),(-.31,.025,-.006,.022),(-.231,.036,.001,.019),(-.207,.048,.004,.020)]
vs=[]
for x,top,bottom,w in stock_sections:
    mid=(top+bottom)/2
    rz=(top-bottom)/2
    for i in range(16):
        a=math.tau*i/16
        vs.append((x,w*math.copysign(abs(math.cos(a))**.6,math.cos(a)),mid+rz*math.copysign(abs(math.sin(a))**.6,math.sin(a))))
fs=[tuple(range(15,-1,-1))]
for k in range(len(stock_sections)-1):
    for i in range(16): fs.append((k*16+i,k*16+(i+1)%16,(k+1)*16+(i+1)%16,(k+1)*16+i))
fs.append(tuple((len(stock_sections)-1)*16+i for i in range(16)))
stock = mesh('Molded_fixed_stock',vs,fs,polymer,bevel=.002)
for p in stock.data.polygons:
    p.use_smooth = len(p.vertices)==4
profile('Rubber_buttplate',[(-.495,.041),(-.483,.043),(-.48,-.089),(-.494,-.092)],.066,rubber,bevel=.003)
for z in [i*.009-.08 for i in range(13)]:
    box('Buttplate_grip_line',(-.496,0,z),(.001,.054,.0015),polymer,bevel=.0003)
box('Stock_hinge_block',(-.208,0,.023),(.019,.052,.061),steel,bevel=.002)
cylinder('Stock_hinge_pin',(-.208,0,-.012),(-.208,0,.061),.006,edge)
oval_ring('Rear_sling_swivel',(-.227,-.027,.008),.009,.016,.0023,steel)

profile('Pistol_grip',[(-.147,-.022),(-.107,-.027),(-.143,-.138),(-.187,-.122),(-.193,-.112)],.031,polymer,bevel=.004)
profile('Grip_base_lip',[(-.192,-.117),(-.142,-.135),(-.145,-.143),(-.196,-.125)],.035,polymer,bevel=.002)
for sign in (-1,1):
    for i in range(16):
        z=-.052-i*.0043
        x=-.134+(z+.052)*.36
        tube('Grip_checkering',[(x-.012,sign*.016,z),(x+.009,sign*.016,z-.006)],.00045,receiver,sides=6)
    cylinder('Grip_fastener',(-.16,sign*.015,-.103),(-.16,sign*.017,-.103),.003,edge,vertices=16)

# Open trigger guard and visible curved trigger.
tube('Trigger_guard',[(-.131,0,-.026),(-.128,0,-.052),(-.117,0,-.064),(-.088,0,-.065),(-.072,0,-.055),(-.065,0,-.027)],.003,steel,sides=12)
tube('Trigger',[(-.103,0,-.025),(-.109,0,-.039),(-.106,0,-.05),(-.097,0,-.054)],.0028,edge,sides=12)

# Handguard with longitudinal molded flutes in its actual surface.
vs=[]
rings=[(.069,.78),(.078,1),(.089,1.06),(.238,1.03),(.248,.92),(.256,.78)]
N=80
for x,s in rings:
    for i in range(N):
        a=math.tau*i/N
        # fine grooves run lengthwise around the rounded rectangular shell
        groove = 1-.055*(max(0,math.cos(10*a))**12)
        y=.029*s*math.copysign(abs(math.cos(a))**.65, math.cos(a))*groove
        z=.06+.034*s*math.copysign(abs(math.sin(a))**.65, math.sin(a))*groove
        vs.append((x,y,z))
fs=[tuple(range(N-1,-1,-1))]
for k in range(len(rings)-1):
    for i in range(N): fs.append((k*N+i,k*N+(i+1)%N,(k+1)*N+(i+1)%N,(k+1)*N+i))
fs.append(tuple((len(rings)-1)*N+i for i in range(N)))
hand=mesh('Fluted_handguard',vs,fs,polymer,bevel=.0005)
for p in hand.data.polygons: p.use_smooth=len(p.vertices)==4
for x in (.074,.248):
    box('Handguard_end_band',(x,0,.06),(.012,.057,.065),steel,bevel=.009)
for sign in (-1,1):
    for i in range(4):
        z=.039+i*.014
        tube('Handguard_longitudinal_rib',[(.092,sign*.030,z),(.105,sign*.032,z),(.225,sign*.031,z),(.239,sign*.028,z)],.002,polymer,sides=10)

# External barrel and upper gas tube, no functional internals.
cylinder('Barrel',(.248,0,.047),(.485,0,.047),.008,steel)
cylinder('Gas_tube',(.25,0,.078),(.354,0,.078),.0055,steel)
cylinder('Gas_block',(.344,0,.047),(.366,0,.047),.013,receiver)
cylinder('Barrel_step',(.449,0,.047),(.462,0,.047),.010,edge)
cylinder('Muzzle_base',(.476,0,.047),(.487,0,.047),.011,steel)
# Open-ended muzzle sleeve, with dark backing for the game prop.
for i in range(6):
    a=math.tau*i/6
    y,z=.010*math.cos(a),.047+.010*math.sin(a)
    cylinder('Muzzle_outer_segment',(.487,y,z),(.514,y,z),.0038,steel,vertices=12)
cylinder('Muzzle_dark_inset',(.484,0,.047),(.486,0,.047),.007,recess)
cylinder('Muzzle_end_band',(.509,0,.047),(.515,0,.047),.012,steel)
# Cut out the apparent muzzle opening through the end cap.
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=.0074, depth=.018, location=(.515,0,.047), rotation=(0,math.pi/2,0))
cutter=bpy.context.object
cap=bpy.data.objects.get('Muzzle_end_band')
mod=cap.modifiers.new('Visible muzzle aperture','BOOLEAN');mod.operation='DIFFERENCE';mod.object=cutter
bpy.context.view_layer.objects.active=cap
bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.data.objects.remove(cutter,do_unlink=True)

profile('Front_sight_tower',[(.345,.052),(.366,.052),(.362,.101),(.358,.117),(.352,.117),(.347,.098)],.012,steel,bevel=.001)
# Sight ears flank the blade; actual daylight between them.
for sign in (-1,1):
    profile('Front_sight_protective_ear',[(.349,.101),(.348,.124),(.351,.133),(.357,.133),(.361,.124),(.36,.101)],.003,steel).location.y=sign*.012
cylinder('Front_sight_blade',(.355,0,.099),(.355,0,.123),.0018,edge,vertices=12)
oval_ring('Front_sling_loop',(.339,-.012,.026),.008,.011,.002,steel)
box('Rear_sight_base',(-.105,0,.109),(.027,.031,.012),steel)
# Rear aperture oriented along the sight line.
pts=[(-.106,.009*math.cos(i*math.tau/40),.122+.009*math.sin(i*math.tau/40)) for i in range(40)]
tube('Rear_aperture',pts,.003,steel,closed=True)
cylinder('Rear_sight_windage',(-.105,-.024,.11),(-.105,.024,.11),.006,steel)

# Separate curved magazine. Local pivot remains at the top insertion point.
mag_sections=[]
for i in range(13):
    t=i/12
    mag_sections.append((-.025+.042*t*t, -.029-.173*t, .028+.003*t, .0125))
vs=[]
for cx,z,hx,hy in mag_sections:
    for i in range(32):
        a=math.tau*i/32
        vs.append((cx+hx*math.copysign(abs(math.cos(a))**.32,math.cos(a)),hy*math.copysign(abs(math.sin(a))**.32,math.sin(a)),z))
fs=[tuple(range(31,-1,-1))]
for k in range(len(mag_sections)-1):
    for i in range(32): fs.append((k*32+i,k*32+(i+1)%32,(k+1)*32+(i+1)%32,(k+1)*32+i))
fs.append(tuple((len(mag_sections)-1)*32+i for i in range(32)))
mesh('Magazine_curved_shell',vs,fs,magmat,mag,bevel=.001)
for sign in (-1,1):
    for offset in (-.017,0,.017):
        points=[]
        for cx,z,hx,hy in mag_sections[1:]: points.append((cx+offset,sign*.013,z+.006))
        tube('Magazine_stamped_flute',points,.0018,steel,mag,sides=10)
box('Magazine_floorplate',(.017,0,-.204),(.066,.029,.006),steel,mag,bevel=.002)
box('Magazine_upper_collar',(-.025,0,-.035),(.058,.028,.01),steel,mag,bevel=.001)
box('Magazine_front_seam',(-.025+.029,0,-.035),(.002,.026,.012),edge,mag,bevel=.0004)

# A shallow visible socket lets the separated magazine leave an actual opening.
cutter=box('Temporary_magazine_socket',(-.025,0,-.04),(.055,.028,.04),recess,None,0)
lower=bpy.data.objects['Lower_receiver']
mod=lower.modifiers.new('Magazine_socket_recess','BOOLEAN');mod.operation='DIFFERENCE';mod.object=cutter
bpy.context.view_layer.objects.active=lower
bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.data.objects.remove(cutter,do_unlink=True)

# An explicit removal demonstration; no weapon operating mechanism is modeled.
rest=mag.location.copy()
for frame,dz,angle in ((1,0,0),(18,0,0),(42,-.16,-.12),(65,-.16,-.12),(90,0,0)):
    mag.location=rest+Vector((0,0,dz));mag.rotation_euler.y=angle
    mag.keyframe_insert('location',frame=frame)
    mag.keyframe_insert('rotation_euler',frame=frame)
scene.frame_end=90
scene.frame_set(1)

# Seam-marked smart UVs for later texture authoring. Materials are local nodes.
for o in list(scene.objects):
    if o.type != 'MESH': continue
    bm=bmesh.new();bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(o.data);bm.free()
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True);bpy.context.view_layer.objects.active=o
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.1519,island_margin=.025)
    bpy.ops.object.mode_set(mode='OBJECT')

# Clean isolated studio review, deliberately outside the authored prop hierarchy.
studio=bpy.data.collections.new('REVIEW_STUDIO');scene.collection.children.link(studio)
def to_studio(o):
    for c in list(o.users_collection): c.objects.unlink(o)
    studio.objects.link(o)
    return o
groundmat=material('Studio slate',(.075,.093,.11),.15,.63)
ground=box('Review_ground',(0,0,-.405),(200,200,.02),groundmat,None,0)
to_studio(ground)
scene.world.color=(.24,.24,.24)
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.22,.25,.3,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.45
def area(name,loc,power,size,color):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);studio.objects.link(o);o.location=loc
    o.rotation_euler=(Vector((0,0,0))-o.location).to_track_quat('-Z','Y').to_euler()
area('Large warm key',(.1,-1.1,1.5),65,1.3,(1,.91,.82))
area('Cool edge',(.2,.8,.8),85,1.0,(.72,.85,1))
area('Stock fill',(-1,-.4,.3),22,.8,(1,1,1))
camera_data=bpy.data.cameras.new('Review_camera')
camera=bpy.data.objects.new('Review_camera',camera_data);studio.objects.link(camera);scene.camera=camera
camera_data.type='ORTHO'
scene.render.engine='CYCLES'
scene.cycles.samples=32
scene.cycles.use_denoising=True
scene.render.resolution_x=1600;scene.render.resolution_y=950;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='AgX'
def view(name,loc,target,scale,frame=1):
    scene.frame_set(frame);camera.location=loc
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
    camera_data.ortho_scale=scale
    scene.render.filepath=str(OUT/'renders'/f'{name}.png')
    bpy.ops.render.render(write_still=True)
view('K2_assembled',(.28,-1.9,.52),(.005,0,-.045),1.18)
view('K2_magazine_detached',(.28,-1.9,.52),(.005,0,-.105),1.24,50)
view('K2_left',(.01,-2,.04),(.01,0,-.04),1.14)
view('K2_right',(.01,2,.04),(.01,0,-.04),1.14)
scene.frame_set(1)
camera.location=(.28,-1.9,.52);camera.rotation_euler=(Vector((.005,0,-.045))-camera.location).to_track_quat('-Z','Y').to_euler();camera_data.ortho_scale=1.18

# Audit evaluated geometry and actual hierarchy, never infer human acceptance.
deps=bpy.context.evaluated_depsgraph_get()
stats={'mesh_objects':0,'evaluated_triangles':0,'nonfinite_vertices':0,'magazine_mesh_objects':0}
bounds=[]
for o in scene.objects:
    if o.type!='MESH' or o==ground: continue
    evaluated=o.evaluated_get(deps);data=evaluated.to_mesh();data.calc_loop_triangles()
    stats['mesh_objects']+=1;stats['evaluated_triangles']+=len(data.loop_triangles)
    if o.parent==mag:stats['magazine_mesh_objects']+=1
    for v in data.vertices:
        p=evaluated.matrix_world@v.co
        stats['nonfinite_vertices']+=int(not all(math.isfinite(x) for x in p))
        bounds.append(p.copy())
    evaluated.to_mesh_clear()
stats['bounds_m']={axis:[min(p[i] for p in bounds),max(p[i] for p in bounds)] for i,axis in enumerate('XYZ')}
stats['checks']={'separate_magazine_parent':stats['magazine_mesh_objects']>0,'magazine_socket_present':socket.parent==body,'finite_vertices':stats['nonfinite_vertices']==0,'uvs_present':all(len(o.data.uv_layers)>0 for o in scene.objects if o.type=='MESH' and o!=ground),'no_paid_service':True}
stats['runtime_validation']='Not run; source asset only'
stats['human_form_approval']='pending'
(OUT/'review/geometry-audit.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')

for i,source in enumerate((Path('C:/Users/kys10/AppData/Local/Temp/codex-clipboard-49ee9831-8edb-49d8-9731-804c417ddf1f.jpg'),Path('C:/Users/kys10/AppData/Local/Temp/codex-clipboard-de4e77e0-9647-4d3f-b9de-ab21b67ad980.jpg')),1):
    shutil.copy2(source,OUT/'references'/f'user-reference-{i}.jpg')
provenance={'authoring':'Original procedural exterior mesh authored in Blender from two user-supplied photographs','date':'2026-11-21','generator':bpy.app.version_string,'script':'Tools/Weapons/create_k2_reference.py','units':'meters','axes':{'forward':'+X','up':'+Z'},'scope':'visual game prop only; no internal functional components','references':[{'path':f'references/user-reference-{i}.jpg','sha256':hashlib.sha256((OUT/'references'/f'user-reference-{i}.jpg').read_bytes()).hexdigest()} for i in (1,2)],'paid_generation':False,'reference_rights':'User supplied; underlying photograph and depicted design rights have not been verified','exports':'Pending human Form review; no runtime asset replaced'}
(OUT/'provenance.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
package=OUT/'review/package'
package.mkdir(exist_ok=True)
def record(filename,changes):
    path=package/filename
    data=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    data.update(changes)
    path.write_text(json.dumps(data,indent=2),encoding='utf-8')
record('room-brief.json',{'roomId':'k2-reference','family':'custom','scope':'standalone exterior source prop; room systems not applicable','purpose':'K2 visual reference with detachable magazine','runtimeSurface':'Editable Blender source; runtime integration outside current scope','boundsMeters':[1.02,.10,.37],'hero':{'id':'k2','role':'complete weapon silhouette','reservedBoundsMeters':[1.02,.10,.37]},'creditBudget':{'maximumCredits':0,'approvalRequired':True},'productionCamera':{'viewport':[1600,950],'location':[.28,-1.9,.52],'target':[.005,0,-.045],'projection':'orthographic','orthographicScale':1.18},'performanceBudget':{'maxSceneTriangles':60000},'symmetry':{'mode':'bilateral','order':2,'appliesTo':['stock silhouette','handguard'],'exceptions':['charging handle','receiver controls']},'circulation':{'description':'Not applicable to standalone prop'},'artifacts':{'visualTarget':'../../references/user-reference-2.jpg'}})
record('props.json',{'generation':{'provider':'local Blender procedural authoring','hardCreditCeiling':0,'chargedAttempts':0,'pricingSource':None,'pricingVerifiedAt':None,'notes':'No Meshy submission; pricing check not applicable'},'assets':[{'id':'k2-body','function':'Exterior visual prop','dimensionsMeters':[1.02,.1,.27],'attachmentFace':'handheld; no support mount','semanticFront':'+X','reuseClass':'hero','imagePrompt':'Not generated: use two supplied side photographs','polygonTarget':50000,'rejectionCriteria':['cropped silhouette','missing stock or sight','nonfinite geometry','magazine fused to body']},{'id':'k2-magazine','function':'Independent removable magazine visual','dimensionsMeters':[.1,.03,.18],'attachmentFace':'+Z insertion end','semanticFront':'+X curved front','reuseClass':'reusable','imagePrompt':'User supplied reference 2','polygonTarget':10000,'rejectionCriteria':['shared body parent geometry','missing removal pivot','missing floorplate']} ]})
record('openings.json',{'openings':[],'primaryArrival':{'openingId':None,'exception':'Standalone prop, no room boundary or arrival'}})
record('room-layout.json',{'units':'meters','surfaces':[],'instances':[{'assetId':'k2-body','source':'../../K2.blend','object':'K2_BODY'},{'assetId':'k2-magazine','source':'../../K2.blend','object':'K2_MAGAZINE'}],'scope':'Editable source preview only; no room composition'})
for_gate={}
for gate in ('function','form','runtime'):
    for_gate[gate]={'status':'pending','approvedBy':'','approvedAt':'','evidence':['../custom-contract.md','../geometry-audit.json','../../renders/K2_assembled.png','../../renders/K2_magazine_detached.png'],'notes':'No human approval inferred. Room-specific requirements are outside standalone prop scope.'}
record('milestone-reviews.json',for_gate)
record('final-report.json',{'gates':{'function':False,'form':False,'runtime':False},'deliverable':'Editable K2.blend source and four prop review renders','geometryAudit':'../geometry-audit.json','reviewRenders':{'prop':['../../renders/K2_assembled.png','../../renders/K2_magazine_detached.png','../../renders/K2_left.png','../../renders/K2_right.png']},'postmortem':{'observations':['A dedicated magazine parent guarantees group-level separation without image-to-3D fused parts','Initial stock shading showed facets; smooth shading and face-normal recalculation applied'],'corrections':['Smoothed molded stock','Added shallow magazine socket','Reduced studio lighting to retain dark material separation'],'remainingRisks':['Photographic proportions are approximate','No baked PBR images or LODs','Human Form approval pending','No runtime validation or deployment']},'proposedLessons':[]})
bpy.ops.object.select_all(action='DESELECT')
mag.select_set(True);bpy.context.view_layer.objects.active=mag
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            a.spaces.active.region_3d.view_distance=1.3
            a.spaces.active.region_3d.view_location=(0,0,-.04)
            a.spaces.active.clip_end=100
            a.spaces.active.region_3d.view_perspective='CAMERA'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'K2.blend'))
print('K2_SOURCE_COMPLETE',json.dumps(stats))
