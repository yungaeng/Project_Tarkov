"""Author an exterior game pistol and detachable magazine, export OBJ and RGBA icons.

Run with Blender --background --threads 8 --python Tools/Weapons/create_pistol.py.
No paid service, working mechanisms, or game build/run. Assembly units are metres.
"""
import bpy
import bmesh
import math
import json
import hashlib
import shutil
import sys
from pathlib import Path
from mathutils import Vector
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'Assets/ArtSource/Weapons/Pistol'
RUNTIME = ROOT / 'Assets/Models/Weapons'
sys.path.insert(0, str(Path(__file__).resolve().parent))
from png_rgba import read, write
for folder in ('references', 'renders', 'review/package'):
    (OUT / folder).mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

def material(name, color, metal, rough):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    return m

steel = material('Blued charcoal steel', (.045,.052,.06), .8,.32)
edge = material('Slide satin flats', (.105,.12,.135), .8,.36)
black = material('Grip black polymer', (.012,.016,.021), .05,.6)
recess = material('Dark recesses', (.005,.007,.01), .25,.5)
magmat = material('Magazine dark steel', (.085,.097,.11), .75,.4)

def empty(name, loc=(0,0,0), parent=None):
    o = bpy.data.objects.new(name, None)
    scene.collection.objects.link(o)
    o.location = loc
    o.parent = parent
    o.empty_display_size = .015
    return o

root = empty('PISTOL_ROOT')
body = empty('PISTOL_BODY', parent=root)
slide = empty('PISTOL_SLIDE', parent=root)
mag = empty('PISTOL_MAGAZINE', (-.048,0,-.025), root)
socket = empty('MagazineSocket', tuple(mag.location), body)
socket['removal_axis'] = '-Z with rearward X tilt'
mag['separable'] = True
mag['item_type'] = 'PistolMagazine'
mag['capacity'] = 15
empty('FiringGrip', (-.015,-.028,-.03), body)
empty('SupportGrip', (-.003,.025,-.037), body)
empty('Muzzle', (.138,0,.033), body)

def mesh(name, verts, faces, mat, parent=body, bevel=.0007):
    d = bpy.data.meshes.new(name)
    d.from_pydata(verts, [], faces)
    d.update()
    bm = bmesh.new(); bm.from_mesh(d)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(d); bm.free()
    o = bpy.data.objects.new(name,d); scene.collection.objects.link(o)
    o.data.materials.append(mat)
    o.parent = parent
    if parent == mag: o.location = -mag.location
    if bevel:
        b = o.modifiers.new('Manufactured edge bevel','BEVEL')
        b.width = bevel; b.segments = 2
        o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return o

def profile(name, points, width, mat, parent=body, bevel=.0007, y=0):
    n = len(points)
    return mesh(name, [(x,yy+y,z) for yy in (-width/2,width/2) for x,z in points],
        [tuple(range(n-1,-1,-1)),tuple(range(n,n*2))] +
        [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)], mat,parent,bevel)

def box(name, loc, size, mat, parent=body, bevel=.0007):
    x,y,z = loc; a,b,c = (v/2 for v in size)
    return mesh(name, [(x+i*a,y+j*b,z+k*c) for i,j,k in
        [(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]],
        [(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)],mat,parent,bevel)

def cylinder(name, a, b, radius, mat, parent=body, vertices=20):
    a,b = Vector(a),Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=radius,depth=(b-a).length,location=(a+b)/2)
    o = bpy.context.object; o.name = name
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = Vector((0,0,1)).rotation_difference(b-a)
    o.data.materials.append(mat); o.parent = parent
    if parent == mag: o.location -= mag.location
    for f in o.data.polygons: f.use_smooth = len(f.vertices)==4
    return o

# A recognizable, photo-inspired service-pistol exterior; no internal mechanism.
profile('Frame', [(-.073,.018),(.13,.018),(.133,.006),(.055,-.007),(.018,-.011),
    (-.017,-.004),(-.032,-.018),(-.073,-.01),(-.084,.001)], .027, steel)
# Split grip walls leave a real open socket instead of a fused solid grip.
grip = [(-.071,-.009),(-.03,-.01),(-.009,-.105),(-.052,-.111),(-.066,-.092)]
for sign in (-1,1):
    profile('Grip_wall',grip,.005,steel,y=sign*.0115)
    profile('Black_grip_panel',[(-.066,-.018),(-.034,-.019),(-.017,-.098),(-.049,-.102),(-.06,-.085)],
        .004,black,y=sign*.016,bevel=.0018)
    for z,x in ((-.033,-.049),(-.087,-.036)):
        cylinder('Grip_screw',(x,sign*.018,z),(x,sign*.019,z),.0032,edge)
        box('Screw_slot',(x,sign*.0192,z),(.0035,.0003,.0007),recess,bevel=.0001)
    for j in range(17):
        z=-.04-j*.0028; x=-.05+(z+.04)*(-.22)
        box('Grip_texture_rib',(x,sign*.0182,z),(.018,.0005,.00055),black,bevel=.00015)
    cylinder('Grip_medallion',(-.042,sign*.018,-.065),(-.042,sign*.0187,-.065),.005,steel)
profile('Grip_frontstrap',[(-.032,-.012),(-.027,-.013),(-.006,-.104),(-.011,-.107)],.023,steel)
profile('Grip_backstrap',[(-.074,-.01),(-.069,-.01),(-.052,-.11),(-.057,-.111)],.024,steel)

# Open-top slide sides, bridge sections and exposed barrel give readable depth.
for sign in (-1,1):
    profile('Slide_side',[(-.075,.021),(.133,.021),(.136,.037),(.127,.049),(-.069,.049),(-.077,.042)],
        .0045,edge,slide,y=sign*.0125,bevel=.001)
    box('Slide_lower_seam',(.028,sign*.015,.021),(.195,.0006,.0012),recess,slide,.0002)
    for i in range(10):
        x=-.067+i*.0025
        box('Rear_slide_serration',(x,sign*.015,.035),(.0009,.0008,.021),steel,slide,.0002)
box('Slide_rear_bridge',(-.05,0,.044),(.044,.022,.01),steel,slide,.001)
box('Slide_front_bridge',(.12,0,.043),(.025,.022,.009),steel,slide,.001)
cylinder('Exposed_barrel',(-.026,0,.033),(.135,0,.033),.0082,steel)
# Annular muzzle lip; bore is a shallow dark visual recess only.
verts=[]
for x,r in ((.132,.0086),(.138,.0086),(.138,.0052),(.133,.0052)):
    verts += [(x,r*math.cos(i*math.tau/32),.033+r*math.sin(i*math.tau/32)) for i in range(32)]
mesh('Muzzle_rim',verts,[(k*32+i,k*32+(i+1)%32,((k+1)%4)*32+(i+1)%32,((k+1)%4)*32+i)
    for k in range(4) for i in range(32)],edge,bevel=0)
cylinder('Muzzle_shadow',(.1325,0,.033),(.1328,0,.033),.0052,recess)
box('Rear_sight',(-.064,0,.052),(.01,.025,.006),steel,slide)
box('Rear_sight_notch',(-.064,0,.055),(.011,.004,.001),recess,slide,.0001)
box('Front_sight',(.117,0,.051),(.008,.0035,.006),steel,slide,.0004)
profile('Hammer',[(-.075,.036),(-.09,.04),(-.087,.05),(-.076,.045)],.012,steel)

# Guard is a hollow extruded ring; the trigger is a separate curved exterior piece.
outer=[(-.023,-.003),(.036,-.005),(.033,-.033),(.023,-.043),(-.003,-.041),(-.017,-.027)]
inner=[(-.015,-.01),(.029,-.011),(.027,-.029),(.019,-.035),(.001,-.034),(-.01,-.024)]
vs=[(x,y,z) for y in (-.007,.007) for poly in (outer,inner) for x,z in poly]
faces=[]; n=6
for i in range(n):
    j=(i+1)%n
    faces += [(i,j,n+j,n+i),(2*n+i,3*n+i,3*n+j,2*n+j),
        (i,2*n+i,2*n+j,j),(n+i,n+j,3*n+j,3*n+i)]
mesh('Open_trigger_guard',vs,faces,steel,bevel=.001)
profile('Curved_trigger',[(.003,-.006),(.008,-.008),(.003,-.023),(.011,-.03),(.008,-.033),(-.002,-.025)],.005,edge)
for sign in (-1,1):
    cylinder('Selector_pin',(-.06,sign*.015,.007),(-.06,sign*.02,.007),.005,steel)
    box('Safety_lever',(-.066,sign*.021,.011),(.021,.003,.005),steel)
    cylinder('Frame_pin',(-.018,sign*.014,.001),(-.018,sign*.015,.001),.0028,edge)
    box('Slide_stop',(-.003,sign*.016,.009),(.027,.003,.004),steel)
cylinder('Magazine_release',(-.029,-.016,-.017),(-.029,-.02,-.017),.0035,edge)

profile('Magazine_shell',[(-.064,-.016),(-.041,-.016),(-.018,-.11),(-.044,-.114)],.015,magmat,mag,.001)
profile('Magazine_floorplate',[(-.046,-.111),(-.015,-.108),(-.013,-.115),(-.046,-.12)],.026,steel,mag,.0012)
for sign in (-1,1):
    for i in range(7):
        z=-.035-i*.009; x=-.052+i*.0021
        cylinder('Magazine_witness_recess',(x,sign*.0075,z),(x,sign*.0079,z),.0015,recess,mag,12)
    profile('Magazine_pressed_flute',[(-.049,-.026),(-.045,-.027),(-.027,-.099),(-.031,-.1)],
        .0008,steel,mag,.0003,y=sign*.0078)

# Editable, synchronized removal motion. Game reload uses the same direction.
for frame,offset in ((1,(0,0,0)),(50,(-.028,0,-.125)),(90,(0,0,0))):
    mag.location=Vector((-.048,0,-.025))+Vector(offset)
    mag.keyframe_insert('location',frame=frame)
scene.frame_end=90; scene.frame_set(1)

scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.35,.4,.48,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.5
for name,loc,power,size in [('Key',(.1,-.45,.65),12,.5),('Rim',(-.1,.35,.4),18,.4),('Fill',(.4,-.1,.1),4,.3)]:
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.size=size
    o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=loc
    o.rotation_euler=(Vector((.02,0,-.025))-o.location).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.objects.new('ReviewCamera',bpy.data.cameras.new('ReviewCamera'))
scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO'
scene.render.engine='CYCLES';scene.cycles.samples=32;scene.cycles.use_denoising=True
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
scene.render.film_transparent=True;scene.view_settings.view_transform='AgX'
scene.render.resolution_percentage=100

def render(name,loc,target,scale,width=1100,height=800,frame=1,only_mag=False):
    scene.frame_set(frame)
    for o in scene.objects:
        if o.type=='MESH':o.hide_render=only_mag and o.parent!=mag
    cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=scale
    scene.render.resolution_x=width;scene.render.resolution_y=height
    scene.render.filepath=str(OUT/'renders'/f'{name}.png')
    bpy.ops.render.render(write_still=True)

render('pistol-assembled',(.3,-.8,.25),(.025,0,-.03),.3)
render('pistol-detached',(.3,-.8,.25),(.015,0,-.075),.46,frame=50)
render('pistol-left',(.02,-1,-.02),(.02,0,-.025),.29)
render('pistol-right',(.02,1,-.02),(.02,0,-.025),.29)
scene.frame_set(1)
for o in scene.objects:
    if o.type=='MESH':o.hide_render=False
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Pistol.blend'))

# Separate common-origin runtime parts, with a compact material-color texture.
parts={'Pistol':[o for o in scene.objects if o.type=='MESH' and o.parent==body],
       'PistolSlide':[o for o in scene.objects if o.type=='MESH' and o.parent==slide],
       'PistolMagazine':[o for o in scene.objects if o.type=='MESH' and o.parent==mag]}
mats=sorted({o.data.materials[0].name for group in parts.values() for o in group})
palette=np.full((32,32*len(mats),4),255,dtype=np.uint8)
for i,name in enumerate(mats):
    color=np.array(bpy.data.materials[name].diffuse_color[:3])
    srgb=np.where(color<=.0031308,color*12.92,1.055*np.power(color,1/2.4)-.055)
    palette[:,i*32:(i+1)*32,:3]=np.rint(srgb*255).astype(np.uint8)
write(RUNTIME/'PistolPalette.png',palette)
report={'date':'2026-11-21','source':'Assets/ArtSource/Weapons/Pistol/Pistol.blend',
        'source_sha256':hashlib.sha256((OUT/'Pistol.blend').read_bytes()).hexdigest(),
        'source_axes':'+X muzzle, +Z up','runtime_axes':'+Z muzzle, +Y up',
        'runtime_point':'(y, z + 0.04, x + 0.04)', 'parts':{},
        'game_build_and_execution':'Not performed; project workflow defers game verification'}
deps=bpy.context.evaluated_depsgraph_get()
for name,objects in parts.items():
    lines=['# Exterior game prop. Common origin, metres, +Z muzzle, +Y up.']
    lines += [f'vt {(i+.5)/len(mats):.8f} 0.5' for i in range(len(mats))]
    vi=ni=count=0;points=[]
    for o in objects:
        ev=o.evaluated_get(deps);d=ev.to_mesh();d.calc_loop_triangles()
        lines.append('o '+o.name.replace(' ','_'))
        for v in d.vertices:
            p=ev.matrix_world@v.co;p=Vector((p.y,p.z+.04,p.x+.04));points.append(tuple(p))
            lines.append(f'v {p.x:.8f} {p.y:.8f} {p.z:.8f}')
        normalmat=ev.matrix_world.to_3x3().inverted().transposed()
        for tri in d.loop_triangles:
            a,b,c=(d.vertices[i].co for i in tri.vertices)
            geometric=(b-a).cross(c-a)
            if geometric.length_squared<1e-24:continue
            uv=mats.index(d.materials[d.polygons[tri.polygon_index].material_index].name)+1
            face=[]
            for li in tri.loops:
                n=d.corner_normals[li].vector
                if n.length_squared<.1:n=geometric.normalized()
                n=normalmat@n;n=Vector((n.y,n.z,n.x)).normalized()
                lines.append(f'vn {n.x:.8f} {n.y:.8f} {n.z:.8f}');ni+=1
                face.append(f'{vi+d.loops[li].vertex_index+1}/{uv}/{ni}')
            lines.append('f '+' '.join(face));count+=1
        vi+=len(d.vertices);ev.to_mesh_clear()
    assert all(math.isfinite(x) for p in points for x in p)
    (RUNTIME/f'{name}.obj').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    report['parts'][name]={'triangles':count,'vertices':vi,'objects':[o.name for o in objects],
        'bounds':[np.min(points,axis=0).tolist(),np.max(points,axis=0).tolist()]}
assert sum(p['triangles'] for p in report['parts'].values())<25000

# Reuse only the existing visual effect, moved and reduced to the pistol muzzle.
lines=[]
for line in (RUNTIME/'MuzzleFlash.obj').read_text().splitlines():
    if line.startswith('v '):
        x,y,z=map(float,line.split()[1:]);line=f'v {x*.5:.8f} {(y-.1497)*.5+.073:.8f} {(z-.75)*.5+.178:.8f}'
    lines.append(line)
(RUNTIME/'PistolMuzzleFlash.obj').write_text('\n'.join(lines)+'\n',encoding='utf-8')

atlaspath=ROOT/'Assets/UI/items.png'
archive=ROOT/'Assets/_Archive/Weapons/BeforePistol-2026-11-21'
archive.mkdir(parents=True,exist_ok=True)
if not (archive/'items.png').exists():shutil.copy2(atlaspath,archive/'items.png')
atlas=read(atlaspath);before=atlas.copy();h,w=atlas.shape[:2]
mask=np.zeros((h,w),dtype=bool)
for name,cell,onlymag in [('inventory-pistol',13,False),('inventory-pistol-magazine',14,True)]:
    l=(cell%4)*w//4;t=(cell//4)*h//4;r=(cell%4+1)*w//4;b=(cell//4+1)*h//4
    target=(-.04,0,-.067) if onlymag else (.023,0,-.03)
    render(name,(target[0]+.08,-1,target[2]+.08),target,.15 if onlymag else .275,r-l,b-t,only_mag=onlymag)
    pixels=read(OUT/'renders'/f'{name}.png');pixels[pixels[:,:,3]==0,:3]=0
    ys,xs=np.nonzero(pixels[:,:,3]>8)
    assert len(xs)>0 and min(xs)>1 and max(xs)<r-l-2 and min(ys)>1 and max(ys)<b-t-2,'Clipped silhouette'
    atlas[t:b,l:r]=pixels;mask[t:b,l:r]=True
assert np.array_equal(atlas[~mask],before[~mask])
write(atlaspath,atlas)
assert np.array_equal(read(atlaspath),atlas)
report['atlas']={'cells':[13,14],'other_pixels_unchanged':True,'transparent_background':True,
    'source':'Direct Cycles renders of the exact exported source meshes'}
report['files']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
    [*(RUNTIME/f'{n}.obj' for n in parts),RUNTIME/'PistolPalette.png',RUNTIME/'PistolMuzzleFlash.obj']}
(OUT/'runtime-install.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
reference=OUT/'references/user-reference.jpg'
if not reference.exists():
    shutil.copy2('C:/Users/kys10/AppData/Local/Temp/codex-clipboard-9f5c7708-307e-4a5a-9d45-89826b726c2c.jpg',reference)
(OUT/'provenance.json').write_text(json.dumps({'authoring':'Original Blender procedural exterior from supplied photograph',
    'blender':bpy.app.version_string,'script':'Tools/Weapons/create_pistol.py','paid_generation':False,
    'reference':'references/user-reference.jpg','reference_sha256':hashlib.sha256(reference.read_bytes()).hexdigest(),
    'rights':'Reference supplied by user; underlying photograph/design rights not verified',
    'scope':'Visual game asset only; approximate photographic proportions; no functional internals'},indent=2),encoding='utf-8')
print('PISTOL_COMPLETE',json.dumps(report))
