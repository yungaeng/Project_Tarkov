"""Blender source-only concept builder. No GLB/bin export or runtime mutation.

Use: blender --background --factory-startup --python this_file.py
Generated .blend retains authored shells, applied Boolean openings and source
collections. Review scenes are expressly Function drafts, not approved Form.
"""
import bpy
import bmesh
import json
import math
from pathlib import Path
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Environment/CoastalCity20261211'
DESIGN=json.loads((OUT/'city-design.json').read_text(encoding='utf-8'))
ASSETS={}
MATERIALS={}


def vec(p): return Vector((p[0],-p[2],p[1]))


def mat(name,rgb):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    node=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    node.inputs['Base Color'].default_value=(*rgb,1)
    node.inputs['Roughness'].default_value=.83
    m.diffuse_color=(*rgb,1)
    MATERIALS[name]=m
    return m


def mesh(name,verts,faces,material,collection,role='structure'):
    data=bpy.data.meshes.new(name)
    data.from_pydata([vec(p) for p in verts],[],faces)
    data.update()
    bm=bmesh.new();bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if role in ['terrain','road'] and sum(f.normal.z for f in bm.faces)<0:
        bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    bm.to_mesh(data);bm.free()
    ob=bpy.data.objects.new(name,data)
    collection.objects.link(ob)
    if material: data.materials.append(MATERIALS[material])
    ob['role']=role
    ob['stage']='unapproved-function-draft'
    return ob


def box(name,p,s,material,col,role='structure'):
    verts=[(p[0]+x*s[0]/2,p[1]+y*s[1]/2,p[2]+z*s[2]/2) for z in [-1,1] for y in [-1,1] for x in [-1,1]]
    return mesh(name,verts,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],material,col,role)


def beam(name,a,b,r,material,col,sides=4):
    a,b=Vector(a),Vector(b)
    axis=(b-a).normalized()
    helper=Vector((0,1,0)) if abs(axis.y)<.9 else Vector((1,0,0))
    u=axis.cross(helper).normalized()*r
    v=axis.cross(u).normalized()*r
    verts=[a+u*math.cos(i*2*math.pi/sides)+v*math.sin(i*2*math.pi/sides) for i in range(sides)]
    verts += [b+u*math.cos(i*2*math.pi/sides)+v*math.sin(i*2*math.pi/sides) for i in range(sides)]
    faces=[tuple(reversed(range(sides))),tuple(range(sides,2*sides))]
    faces += [(i,(i+1)%sides,(i+1)%sides+sides,i+sides) for i in range(sides)]
    return mesh(name,verts,faces,material,col,'fixture')


def cut(wall,name,p,s,col):
    cutter=box('CUT_'+name,p,s,None,col)
    mod=wall.modifiers.new('Opening_'+name,'BOOLEAN')
    mod.operation='DIFFERENCE'
    mod.solver='EXACT'
    mod.object=cutter
    bpy.context.view_layer.objects.active=wall
    wall.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    wall.select_set(False)
    wall['opening_'+name]=True
    bpy.data.objects.remove(cutter,do_unlink=True)


def collection(name):
    c=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    ASSETS[name]=c
    return c


def building(aid,w,d,h,explore=False,closed=False):
    c=collection(aid)
    wallmat='brick' if explore else 'plaster'
    box('foundation',(0,.09,0),(w+.3,.18,d+.3),'concrete',c,'floor')
    fronts=[]
    for side in [-1,1]:
        wall=box(f'wall_z_{side}',(0,h/2,side*d/2),(w,h,.25),wallmat,c)
        fronts.append(wall)
        if not closed and not (explore and side==1):
            dw=2.4 if explore or side==1 else 4
            dh=2.6 if explore else 3
            cut(wall,f'{aid}_door_{side}',(0,dh/2,side*d/2),(dw,dh,.8),c)
            for x in [-dw/2-.07,dw/2+.07]:
                box('entry_jamb',(x,dh/2,side*d/2-.17),(.12,dh,.12),'steel',c,'fixture')
            box('entry_header',(0,dh+.07,side*d/2-.17),(dw+.25,.14,.12),'steel',c,'fixture')
        for fy in ([0,3.4] if explore else [0]):
            for x in ([-7,-3.8,3.8,7] if explore else [-8,-5,5,8]):
                if not closed:
                    cut(wall,f'window_{side}_{fy}_{x}',(x,fy+1.8,side*d/2),(2,1.4,.8),c)
                else:
                    box('sealed_window',(x,3.4,side*d/2-.14),(2,1.5,.08),'darkglass',c,'fixture')
                if not closed:
                    # Glass panes are visual; collision/navigation will use shell apertures.
                    box('window_glass',(x,fy+1.8,side*d/2),(1.98,1.38,.025),'glass',c,'fixture')
                    box('window_sill',(x,fy+1.04,side*d/2),(2.18,.12,.42),'concrete',c,'fixture')
    for side in [-1,1]:
        box('side_wall',(side*w/2,h/2,0),(.25,h,d+.25),wallmat,c)
    roof=box('flat_roof',(0,h+.12,0),(w+.55,.24,d+.55),'roof',c,'roof')
    for side in [-1,1]:
        box('parapet',(side*w/2,h+.43,0),(.22,.5,d+.5),'concrete',c,'roof')
    if explore:
        slab=box('floor_2',(0,3.48,0),(w,.2,d),'concrete',c,'upper-floor')
        cut(slab,'stairwell',(0,3.48,5.2),(3,1,6.2),c)
        # Two 1.2m runs, 20 risers at 0.17m, a shared 1.7m landing.
        for i in range(10):
            box('stair_up_1',(-.72,.18+(i+1)*.17/2,3+i*.27),(1.2,(i+1)*.17,.27),'concrete',c,'stairs')
            box('stair_up_2',(.72,.18+(1.7+(i+1)*.17)/2,5.43-i*.27),(1.2,1.7+(i+1)*.17,.27),'concrete',c,'stairs')
        box('half_landing',(0,1.78,6.18),(2.8,.2,1.3),'concrete',c,'stairs')
        box('top_landing',(.72,3.48,2.5),(1.3,.2,1),'concrete',c,'stairs')
        for floor in [.18,3.58]:
            # Four real rooms open into a 3m central hallway on each storey.
            for side in [-1,1]:
                ph=3.2 if floor<1 else 3.38
                wall=box('hall_partition',(side*1.6,floor+ph/2,0),(.18,ph,d-.25),'plaster',c,'partition')
                for z in [-4.2,1.2]:
                    cut(wall,f'room_{floor}_{side}_{z}',(side*1.6,floor+1.175,z),(.7,2.35,1.6),c)
                box('room_divider',(side*6.3,floor+ph/2,-.9),(9.2,ph,.18),'plaster',c,'partition')
        for x,front,back in [(-1.5,1.35,2.88),(1.5,4.58,3.05)]:
            beam('stair_handrail',(x,front,2.86),(x,back,5.565),.035,'steel',c)
            for z,top in [(2.86,front),(5.565,back)]:
                beam('handrail_post',(x,top-1,z),(x,top,z),.025,'steel',c)
        beam('stairwell_guard',(-1.4,4.58,8.25),(1.4,4.58,8.25),.035,'steel',c)
        for x in [-1.4,1.4]:beam('guard_post',(x,3.58,8.25),(x,4.58,8.25),.025,'steel',c)
        c['floorCount']=2
        c['roomsPerFloor']=4
        c['stairClearWidthMeters']=1.2
    if not explore and not closed:
        box('shop_fascia',(0,3.55,-d/2-.19),(w*.8,.58,.18),'olive',c,'fixture')
        box('counter',(-w/2+3,.57,1),(1.4,1.14,5),'wood',c,'fixture')
        for x in [-w/2+.45,w/2-.45]:
            box('exterior_pier',(x,2.1,-d/2-.24),(.45,4.2,.48),'concrete',c,'fixture')
    if closed:
        box('sealed_service_door',(0,1.15,-d/2-.14),(1.4,2.3,.08),'steel',c,'fixture')
        c['entryAllowed']=False
    else:
        c['entryAllowed']=True
    return c


def tent():
    c=collection('military_tent_24')
    w,d,h=6.8,13.2,3.7
    # Continuous substrates; openings are applied before trim. Canvas thickness .04m.
    for side in [-1,1]:
        box('canvas_side',(side*w/2,1.15,0),(.04,2.3,d),'canvas',c)
        wall=box('canvas_end',(0,1.85,side*d/2),(w,3.7,.04),'canvas',c)
        # Remove the upper corners to match a ridge roof, then the 2.4m end aperture.
        cut(wall,'tent_end',(0,1.3,side*d/2),(2.4,2.6,.3),c)
        # Clip the end-wall profile to the pentagonal tent gable with an intersection.
        verts=[(-3.4,0,side*d/2-.2),(3.4,0,side*d/2-.2),(3.4,2.3,side*d/2-.2),(0,3.7,side*d/2-.2),(-3.4,2.3,side*d/2-.2)]
        verts += [(x,y,side*d/2+.2) for x,y,z in verts[:5]]
        profile=mesh('gable_cut',verts,[tuple(reversed(range(5))),tuple(range(5,10))]+[(i,(i+1)%5,(i+1)%5+5,i+5) for i in range(5)],None,c)
        mod=wall.modifiers.new('gable_profile','BOOLEAN');mod.operation='INTERSECT';mod.object=profile
        bpy.context.view_layer.objects.active=wall;bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(profile,do_unlink=True)
    for side in [-1,1]:
        roof=mesh('canvas_roof',[(0,3.7,-d/2),(side*w/2,2.3,-d/2),(side*w/2,2.3,d/2),(0,3.7,d/2)],[(0,1,2,3)],'canvas',c,'roof')
        mod=roof.modifiers.new('canvas_thickness','SOLIDIFY');mod.thickness=.04
        bpy.context.view_layer.objects.active=roof;bpy.ops.object.modifier_apply(modifier=mod.name)
    box('groundsheet',(0,.015,0),(6.7,.03,13.1),'olive',c,'floor')
    for z in [-6.4,-3.2,0,3.2,6.4]:
        for side in [-1,1]:
            beam('frame_leg',(side*3.3,0,z),(side*3.3,2.27,z),.045,'steel',c)
            beam('frame_roof',(side*3.3,2.27,z),(0,3.64,z),.045,'steel',c)
    # Sideways cots: feet toward central aisle. 12 on each side, no bunk ambiguity.
    for side in [-1,1]:
        for i in range(12):
            x,z=side*2.25,-5.9+i*1.07
            box(f'cot_{side}_{i:02}',(x,.48,z),(1.9,.08,.7),'khaki',c,'cot')
            for lx in [-.7,.7]:
                box('cot_leg',(x+lx,.225,z),(.08,.45,.6),'steel',c,'cot')
    c['capacity']=24
    c['centralAisleMeters']=2.5
    c['endOpeningMeters']=2.4
    return c


def tent_variants():
    shell=ASSETS['military_tent_24']
    for aid in ['military_tent_command','military_tent_storage']:
        c=collection(aid)
        for ob in shell.objects:
            if ob.get('role')!='cot': c.objects.link(ob)
        c['shellCapacityPersons']=24
        c['centralAisleMeters']=2.4
        if aid.endswith('command'):
            c['centralAisleMeters']=0
            c['circulation']='Two bypasses around the central operations table, minimum 1.2m; 2.4m end arrivals.'
            box('operations_map_table',(0,.82,-.4),(2.6,.14,2.1),'wood',c,'furniture')
            box('map_surface',(0,.90,-.4),(2.4,.02,1.9),'khaki',c,'furniture')
            for x in [-1.05,1.05]:
                for z in [-1.2,.4]:box('map_table_leg',(x,.38,z),(.09,.76,.09),'steel',c,'furniture')
            for z in [-4,3.8]:
                box('field_desk',(-2.2,.76,z),(1.6,.12,1),'wood',c,'furniture')
                for x in [-2.8,-1.6]:box('desk_support',(x,.35,z),(.12,.7,.8),'steel',c,'furniture')
                box('radio',(-2.2,1.0,z),(.7,.38,.35),'steel',c,'communications')
                beam('radio_antenna',(-2.45,1.15,z),(-2.45,1.85,z),.012,'steel',c)
                box('radio_face',(-2.2,1,z-.18),(.55,.25,.025),'darkglass',c,'communications')
            box('briefing_board',(3.22,1.6,1.2),(.12,1.5,2.2),'olive',c,'furniture')
            for z in [.25,2.15]:beam('board_leg',(3.2,0,z),(3.2,2.35,z),.035,'steel',c)
            for x,z in [(1.9,-3),(1.9,3),(-1.9,-2)]:
                box('field_stool',(x,.45,z),(.52,.08,.52),'khaki',c,'furniture')
                for dx in [-.2,.2]:box('stool_leg',(x+dx,.21,z),(.055,.42,.45),'steel',c,'furniture')
            c['purpose']='command post; no rows of beds'
        else:
            for side in [-1,1]:
                for z in [-4.7,-1.5,1.7,4.9]:
                    x=side*2.45
                    for dz in [-1.05,1.05]:
                        for dx in [-.48,.48]:box('rack_upright',(x+dx,1.1,z+dz),(.06,2.2,.06),'steel',c,'furniture')
                    for level in [.18,.92,1.66]:
                        box('supply_shelf',(x,level,z),(1.05,.055,2.3),'steel',c,'furniture')
                        for dz in [-.63,.63]:
                            box('supply_crate',(x,level+.3,z+dz),(.8,.55,.92),'wood' if dz<0 else 'olive',c,'cargo')
                            box('crate_lid',(x,level+.59,z+dz),(.85,.04,.96),'khaki',c,'cargo')
            c['purpose']='supply storage; clear centre cargo aisle'


def obstacles():
    c=collection('barbed_wire')
    # Shared vertices keep the coil truly low-poly instead of a bevelled curve.
    verts=[];faces=[];steps=96;sides=4
    for i in range(steps+1):
        t=i/steps;angle=t*20*math.pi
        p=Vector((-2+4*t,.62+.48*math.sin(angle),.48*math.cos(angle)))
        tangent=Vector((4,.48*20*math.pi*math.cos(angle),-.48*20*math.pi*math.sin(angle))).normalized()
        u=tangent.cross(Vector((0,1,0))).normalized()*.018;v=tangent.cross(u).normalized()*.018
        verts += [p+u*math.cos(j*2*math.pi/sides)+v*math.sin(j*2*math.pi/sides) for j in range(sides)]
    for i in range(steps):
        for j in range(sides): faces.append((i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j))
    faces += [tuple(reversed(range(sides))),tuple(range(steps*sides,(steps+1)*sides))]
    mesh('concertina_coil',verts,faces,'steel',c,'obstacle')
    for i in range(0,steps,4):
        t=i/steps;a=t*20*math.pi;p=Vector((-2+4*t,.62+.48*math.sin(a),.48*math.cos(a)))
        for sign in [-1,1]: beam('barb',p,p+Vector((.09*sign,.09,.09*sign)),.012,'rust',c,3)
    for x in [-1.85,1.85]:
        beam('stake',(x,0,0),(x,1.2,0),.04,'steel',c)
        beam('foot',(x,0,-.65),(x,0,.65),.035,'steel',c)
    c['collisionContract']='One 4x1.2x1.3m OBB; do not collide each barb.'
    c=collection('jersey_barrier')
    profile=[(-.325,0),(.325,0),(.325,.25),(.15,.65),(.12,1.05),(-.12,1.05),(-.15,.65),(-.325,.25)]
    verts=[(x,y,z) for x in [-1.5,1.5] for z,y in profile]
    mesh('jersey_concrete',verts,[tuple(reversed(range(8))),tuple(range(8,16))]+[(i,(i+1)%8,(i+1)%8+8,i+8) for i in range(8)],'concrete',c,'obstacle')
    for x in [-1.02,0,1.02]:
        box('reflector',(x,.84,-.146),(.48,.22,.018),'yellow',c,'fixture')
    return c


def scene(name,col=None):
    s=bpy.data.scenes.new(name)
    if col: s.collection.children.link(col)
    s.unit_settings.system='METRIC'
    s.render.engine='BLENDER_EEVEE'
    s.render.resolution_x=960;s.render.resolution_y=720;s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG'
    s.render.film_transparent=False
    s.world=bpy.data.worlds.new(name+'_world');s.world.use_nodes=True
    bg=next(n for n in s.world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs['Color'].default_value=(.74,.77,.80,1);bg.inputs['Strength'].default_value=.7
    s.view_settings.view_transform='Standard'
    sun=bpy.data.lights.new(name+'_sun','SUN');sun.energy=2.2;sun.angle=math.radians(20)
    ob=bpy.data.objects.new(name+'_sun',sun);s.collection.objects.link(ob);ob.rotation_euler=(.42,-.6,-.5)
    cam=bpy.data.cameras.new(name+'_camera');cam.type='ORTHO';cam.clip_end=3000
    ob=bpy.data.objects.new(name+'_camera',cam);s.collection.objects.link(ob);s.camera=ob
    return s


def camera(s,location,target,scale):
    s.camera.location=vec(location)
    s.camera.rotation_euler=(vec(target)-s.camera.location).to_track_quat('-Z','Y').to_euler()
    s.camera.data.ortho_scale=scale


def render(s,path):
    s.render.filepath=str(OUT/path)
    bpy.ops.render.render(write_still=True,scene=s.name)


def instance(col,source,name,p,yaw=0):
    ob=bpy.data.objects.new(name,None)
    ob.instance_type='COLLECTION';ob.instance_collection=source
    ob.location=vec(p);ob.rotation_euler.z=math.radians(yaw)
    col.objects.link(ob)
    return ob


def ribbon(name,points,width,material,col,y=.03):
    verts=[];faces=[]
    for a,b in zip(points,points[1:]):
        dx,dz=b[0]-a[0],b[2]-a[2];length=math.hypot(dx,dz)
        if length==0: continue
        ox,oz=-dz/length*width/2,dx/length*width/2
        offset=len(verts)
        verts += [(a[0]+ox,y,a[2]+oz),(b[0]+ox,y,b[2]+oz),(b[0]-ox,y,b[2]-oz),(a[0]-ox,y,a[2]-oz)]
        faces.append(tuple(offset+i for i in range(4)))
    return mesh(name,verts,faces,material,col,'road')


def coord(p): return [(p[0]-37)*500/697-250,0,(p[1]-33)*720/1009-360]


def plan():
    c=bpy.data.collections.new('DraftCityPlan');bpy.context.scene.collection.children.link(c)
    land=[coord(p) for p in DESIGN['landPixels']]
    mesh('land',land,[tuple(range(len(land)))],'planland',c,'terrain')
    coast=DESIGN['shorelinePixels']
    forest=[coord(p) for p in [(37,33),(734,33),(734,995)]+list(reversed(coast))]
    forest=[(p[0],-.08,p[2]) for p in forest]
    mesh('mountain_forest',forest,[tuple(range(len(forest)))],'planhill',c,'terrain')
    sea=[coord(p) for p in coast+[(734,1042),(37,1042)]]
    sea=[(p[0],-.15,p[2]) for p in sea]
    mesh('sea',sea,[tuple(range(len(sea)))],'plansea',c,'terrain')
    for r in DESIGN['roads']:
        ribbon(r['id']+'_sidewalk',r['points'],r['widthMeters']+2*r.get('sidewalkWidthMeters',1.5),'concrete',c,y=.012)
        ribbon(r['id'],r['points'],r['widthMeters'],'planroad',c,y=.025)
        if r['widthMeters']>10:
            ribbon(r['id']+'_median',r['points'],.35,'yellow',c,y=.035)
    for b in DESIGN['buildings']:
        ob=instance(c,ASSETS[b['assetId']],b['id'],b['position'],b['yaw'])
        ob.scale.x=ob.scale.y=b.get('footprintScale',1)
        ob.scale.z=b.get('heightScale',1)
    for t in DESIGN['tents']: instance(c,ASSETS[t['assetId']],t['id'],t['position'],t['yaw'])
    for b in DESIGN['specialBuildings']:
        w,h,d=b['dimensionsMeters'];p=b['position']
        ob=box(b['id'],(0,h/2,0),(w,h,d),'concrete',c,'landmark-draft')
        ob.location=vec(p);ob.rotation_euler.z=math.radians(b.get('yaw',0))
    for cp in DESIGN['checkpoints']:
        x,y,z=cp['position']
        yaw=cp.get('yaw',0);a=math.radians(yaw)
        def at(lx,lz):return (x+lx*math.cos(a)+lz*math.sin(a),0,z-lx*math.sin(a)+lz*math.cos(a))
        # Two offset obstacles preserve the 5m clear lane; main eastern gate is distinct.
        for side in [-1,1]:
            instance(c,ASSETS['jersey_barrier'],cp['id']+'_barrier',at(side*4.3,0),yaw)
            instance(c,ASSETS['barbed_wire'],cp['id']+'_wire',at(side*7,0),yaw)
        booth=box(cp['id']+'_booth',(0,1.4,0),(3,2.8,3),'olive',c,'guard-booth')
        booth.location=vec(at(9,4));booth.rotation_euler.z=math.radians(yaw)
    for x,z,rx,rz in DESIGN['hillsPixels']:
        p=coord((x,z));verts=[(p[0],4,p[2])]
        for i in range(24): verts.append((p[0]+rx*500/697*math.cos(i*math.tau/24),0,p[2]+rz*720/1009*math.sin(i*math.tau/24)))
        mesh('hill',verts,[(0,i+1,(i+1)%24+1) for i in range(24)],'planhill',c,'terrain')
    s=scene('CITY_Function_Plan',c);s.render.resolution_x=1000;s.render.resolution_y=1440
    camera(s,(0,900,0),(0,0,0),750)
    render(s,'plans/city-overview.png')
    # Clay monochrome projection from actual geometry, independent of semantic overlays.
    for m in list(bpy.data.materials):
        if not m.use_nodes: continue
        node=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if node:
            color=node.inputs['Base Color'].default_value
            level=.2126*color[0]+.7152*color[1]+.0722*color[2]
            node.inputs['Base Color'].default_value=(level,level,level,1)
    roofs=[o for col in ASSETS.values() for o in col.objects if o.get('role')=='roof']
    upper=[o for col in ASSETS.values() for o in col.objects if o.get('role')=='upper-floor']
    for o in roofs: o.hide_render=True
    for o in upper: o.hide_render=True
    render(s,'plans/lower-room.png')
    for o in upper: o.hide_render=False
    for o in roofs: o.hide_render=False
    render(s,'plans/reflected-ceiling.png')
    return s


def build_source():
    # Keep the user's currently open scenes; author into a new scene only.
    author=bpy.data.scenes.new('CITY_AssetAuthoring_DRAFT')
    bpy.context.window.scene=author
    palette=dict(concrete=(.46,.46,.42),plaster=(.60,.57,.48),brick=(.40,.25,.17),roof=(.22,.25,.25),steel=(.17,.22,.22),rust=(.33,.21,.12),glass=(.24,.36,.38),darkglass=(.12,.19,.20),olive=(.25,.29,.13),wood=(.31,.22,.12),canvas=(.27,.31,.15),khaki=(.40,.39,.22),yellow=(.73,.55,.11),planland=(.78,.78,.73),plansea=(.48,.57,.61),planroad=(.19,.20,.20),planhill=(.58,.63,.46))
    for k,v in palette.items(): mat(k,v)
    building('facade_closed',22,18,10,closed=True)
    building('shop_lobby',24,16,4.16)
    building('house_explore',22,18,6.96,explore=True)
    tent();tent_variants();obstacles()
    return palette


def render_assets(asset_ids=None):
    metrics={}
    budget={a['id']:a['targetPolycount'] for a in json.loads((OUT/'props.json').read_text(encoding='utf-8'))['assets']}
    for aid,c in ASSETS.items():
        if asset_ids and aid not in asset_ids: continue
        tris=0
        for o in c.objects:
            if o.type=='MESH':
                o.data.calc_loop_triangles();tris+=len(o.data.loop_triangles)
        metrics[aid]=dict(triangles=tris,triangleBudget=budget[aid],withinBudget=tris<=budget[aid],meshObjects=len([o for o in c.objects if o.type=='MESH']))
        s=scene('ASSET_'+aid,c)
        dims=[v for a in json.loads((OUT/'props.json').read_text())['assets'] if a['id']==aid for v in a['dimensionsMeters']]
        span=max(dims[0],dims[2]);h=dims[1]
        camera(s,(span*.9,h+span*.8,-span*1.1),(0,h*.36,0),span*1.65)
        render(s,Path('images')/(aid+'.png'))
        if aid in ['house_explore','shop_lobby','military_tent_24','military_tent_command','military_tent_storage']:
            hidden=[o for o in c.objects if o.get('role') in ['roof','upper-floor']]
            for o in hidden:o.hide_render=True
            camera(s,(span*.8,h+span*1.2,-span*.9),(0,h*.24,0),span*1.6)
            render(s,Path('images')/(aid+'-interior.png'))
            for o in hidden:o.hide_render=False
        if aid=='house_explore':
            camera(s,(0,3.6,-40),(0,3.6,0),27)
            render(s,'plans/house-elevation.png')
    path=OUT/'mesh-metrics.json'
    prior=json.loads(path.read_text()) if path.exists() else {}
    prior.update(metrics)
    path.write_text(json.dumps(prior,indent=2)+'\n')
    print('ASSET_PREVIEWS_COMPLETE',json.dumps(metrics))


def save_source(palette):
    city=plan()
    # Restore source material colors before saving; monochrome is a review-only view.
    for k,v in palette.items():
        node=next(n for n in MATERIALS[k].node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        node.inputs['Base Color'].default_value=(*v,1)
    bpy.context.window.scene=city
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'coastal-city-source.blend'),copy=True)
    print('SOURCE_ONLY_COMPLETE')


def main():
    palette=build_source()
    render_assets()
    save_source(palette)


if __name__=='__main__': main()
