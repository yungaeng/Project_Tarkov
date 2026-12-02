"""Blender background: revise runtime exterior meshes for K2 and K5 iron sights.

Uses the currently installed game meshes, preserves independent magazine/slide
parts, and saves an editable source copy plus direct mesh previews. No internals.
"""
import bpy, math, json, hashlib, sys, struct
from pathlib import Path
from mathutils import Vector, Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from png_rgba import read,write
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
RUNTIME=ROOT/'Assets/Models/Weapons'
OUT=ROOT/'Assets/ArtSource/Weapons/ServiceSights'
BACKUP=ROOT/'.build/wardrobe-sights-20261202/before-weapons'
FILES=['Rifle','Magazine','Bolt','MuzzleFlash','Pistol','PistolSlide','PistolMagazine','PistolMuzzleFlash']

def read_obj(path):
    positions=[];uvs=[];groups={};name='Default'
    for line in path.read_text().splitlines():
        s=line.split()
        if not s:continue
        if s[0]=='o':name=s[1]
        elif s[0]=='v':positions.append(tuple(map(float,s[1:4])))
        elif s[0]=='vt':uvs.append(tuple(map(float,s[1:3])))
        elif s[0]=='f':
            face=[]
            for token in s[1:]:
                p=token.split('/');face.append((positions[int(p[0])-1],uvs[int(p[1])-1] if len(p)>1 and p[1] else (.5,.5)))
            for i in range(1,len(face)-1):groups.setdefault(name,[]).append([face[0],face[i],face[i+1]])
    return groups

def box(groups,name,centre,size,uv):
    x,y,z=centre;a,b,c=[n*.5 for n in size]
    v=[(x+i*a,y+j*b,z+k*c) for i,j,k in [(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]]
    faces=[(0,2,6,4),(1,5,7,3),(0,4,5,1),(2,3,7,6),(0,1,3,2),(4,6,7,5)]
    for f in faces:
        for tri in ((f[0],f[1],f[2]),(f[0],f[2],f[3])):groups.setdefault(name,[]).append([(v[i],uv) for i in tri])

def profile_xy(groups,name,outline,z,depth,uv):
    n=len(outline);v=[(x,y,zz) for zz in (z-depth/2,z+depth/2) for x,y in outline]
    for side in (list(range(n-1,-1,-1)),list(range(n,2*n))):
        for i in range(1,n-1):groups.setdefault(name,[]).append([(v[k],uv) for k in (side[0],side[i],side[i+1])])
    for i in range(n):
        j=(i+1)%n
        for tri in ((i,j,n+j),(i,n+j,n+i)):groups.setdefault(name,[]).append([(v[k],uv) for k in tri])

def ring(groups,name,centre,outer,inner,depth,uv):
    x,y,z=centre;v=[];N=64
    for zz,rr in ((z-depth/2,outer),(z+depth/2,outer),(z-depth/2,inner),(z+depth/2,inner)):
        v.extend([(x+rr*math.cos(i*math.tau/N),y+rr*math.sin(i*math.tau/N),zz) for i in range(N)])
    for i in range(N):
        j=(i+1)%N
        for f in ((i,j,N+j,N+i),(2*N+i,3*N+i,3*N+j,2*N+j),(i,2*N+i,2*N+j,j),(N+i,N+j,3*N+j,3*N+i)):
            for tri in ((f[0],f[1],f[2]),(f[0],f[2],f[3])):groups.setdefault(name,[]).append([(v[k],uv) for k in tri])

def export(path,groups):
    lines=['# Exterior game mesh, metres; +Y up +Z forward.'];idx=0
    for name,triangles in groups.items():
        lines.append('o '+name)
        for tri in triangles:
            n=(Vector(tri[1][0])-Vector(tri[0][0])).cross(Vector(tri[2][0])-Vector(tri[0][0]))
            if n.length<1e-12:continue
            n.normalize()
            for p,uv in tri:
                lines += ['v '+' '.join(f'{q:.8f}' for q in p),'vt '+' '.join(f'{q:.8f}' for q in uv),'vn '+' '.join(f'{q:.8f}' for q in n)]
            lines.append('f '+' '.join(f'{idx+i}/{idx+i}/{idx+i}' for i in (1,2,3)));idx+=3
    path.write_text('\n'.join(lines)+'\n',encoding='utf8')

def run():
    if (OUT/'manifest.json').exists() and not all((BACKUP/(name+'.obj')).exists() for name in FILES):
        raise RuntimeError('The original mesh backup is required to regenerate this revision; edit service-sights.blend instead. Refusing to rescale an already revised pistol.')
    OUT.mkdir(parents=True,exist_ok=True);BACKUP.mkdir(parents=True,exist_ok=True)
    parts={}
    for name in FILES:
        original=BACKUP/(name+'.obj')
        if not original.exists():original.write_bytes((RUNTIME/(name+'.obj')).read_bytes())
        parts[name]=read_obj(original)
    for name in ('PistolPalette.png','K2Palette.png'):
        if not (BACKUP/name).exists():(BACKUP/name).write_bytes((RUNTIME/name).read_bytes())
    # User-facing right: the first-person camera looks along +Z, so screen-right
    # is model -X. Mirror only the external moving handle and reverse winding.
    for name,tris in parts['Bolt'].items():
        parts['Bolt'][name]=[[((-p[0],p[1],p[2]),uv) for p,uv in tri[::-1]] for tri in tris]
    rifle=parts['Rifle'];steel=(.07142857,.5)
    for name in list(rifle):
        if name.startswith(('Front_sight_','Rear_aperture','Rear_sight_')):del rifle[name]
    # K2 daylight aperture and circular protective hood, with clear through-holes.
    rear=(0,.22905586,.09308453);front=(0,.23011369,.58074642)
    ring(rifle,'K2_Rear_day_aperture',rear,.0105,.0049,.0035,steel)
    box(rifle,'K2_Rear_leaf_stem',(0,.216,.09308453),(.021,.016,.0035),steel)
    box(rifle,'K2_Rear_base',(0,.210,.09308453),(.035,.008,.026),steel)
    ring(rifle,'K2_Front_round_hood',front,.0135,.0112,.007,steel)
    # The user reference shows a tapered blade inside the round hood.
    post=[]
    for z in (front[2]-.0012,front[2]+.0012):
        post += [(-.0022,front[1]-.0112,z),(.0022,front[1]-.0112,z),(.00085,front[1],z),(-.00085,front[1],z)]
    for f in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
        for tri in ((f[0],f[1],f[2]),(f[0],f[2],f[3])):rifle.setdefault('K2_Front_post',[]).append([(post[i],steel) for i in tri])
    box(rifle,'K2_Front_tower',(0,.1935,front[2]),(.013,.046,.014),steel)
    k2palette=read(BACKUP/'K2Palette.png');k2count=k2palette.shape[1]//32
    green=np.full((32,32,4),255,dtype=np.uint8);green[:,:,:3]=(160,207,132)
    write(RUNTIME/'K2Palette.png',np.concatenate([k2palette,green],axis=1))
    for part in ('Rifle','Magazine','Bolt','MuzzleFlash'):
        for name,tris in parts[part].items():parts[part][name]=[[(p,(uv[0]*k2count/(k2count+1),uv[1])) for p,uv in tri] for tri in tris]
    marker=(0,front[1]+.0123,front[2]-.0039)
    ring(rifle,'K2_Front_marker_mount',marker,.0022,0,.0008,(.5/(k2count+1),.5))
    ring(rifle,'K2_Front_green_marker',(marker[0],marker[1],marker[2]-.0005),.0015,0,.0003,((k2count+.5)/(k2count+1),.5))
    pistol=parts['PistolSlide']
    # User marked the two projecting rear control lugs in the ADS screenshot.
    # Remove their exterior meshes on both sides; keep the grip/frame intact.
    for name in list(parts['Pistol']):
        if name.startswith(('Safety_lever','Selector_pin')):del parts['Pistol'][name]
    for name in list(pistol):
        if name.startswith(('Rear_sight','Front_sight','Slide_front_bridge','Slide_rear_bridge')):del pistol[name]
    # K5 has a covered slide with a right-side ejection opening, not an open-top barrel.
    dark=(.7,.5)
    box(pistol,'K5_Slide_roof_rear',(0,.0875,-.006),(.026,.005,.060),dark)
    box(pistol,'K5_Slide_roof_front',(0,.0875,.123),(.026,.005,.092),dark)
    box(pistol,'K5_Slide_roof_port_left',(-.009,.0875,.052),(.008,.005,.050),dark)
    # Match the supplied K5 rear photograph: a rounded slide back and compact,
    # chamfered sight shoulders rather than tall square projecting towers.
    profile_xy(pistol,'K5_Rounded_slide_back',[(-.013,.062),(.013,.062),(.013,.080),(.011,.086),(.006,.089),(-.006,.089),(-.011,.086),(-.013,.080)],-.036,.002,dark)
    # The rear notch is empty geometry. The front post's top aligns with both shoulders.
    for side in (-1,1):
        outline=[(.0019,.090),(.0101,.090),(.0101,.094),(.0091,.095),(.0019,.095)]
        if side<0:outline=[(-x,y) for x,y in outline][::-1]
        profile_xy(pistol,'K5_Rear_notch_shoulder_'+str(side),outline,-.024,.009,dark)
    box(pistol,'K5_Rear_notch_floor',(0,.0908,-.024),(.020,.0016,.009),dark)
    box(pistol,'K5_Front_post',(0,.0925,.157),(.0036,.005,.007),dark)
    # Original K5 profile dimensions are approximated visually; keep all subparts in sync.
    def k5_point(p):return (p[0]*.9,.04+(p[1]-.04)*.82,.04+(p[2]-.04)*.84)
    palette=read(BACKUP/'PistolPalette.png');count=palette.shape[1]//32
    white=np.full((32,32,4),255,dtype=np.uint8);newpalette=np.concatenate([palette,white],axis=1)
    write(RUNTIME/'PistolPalette.png',newpalette)
    for part in ('Pistol','PistolSlide','PistolMagazine','PistolMuzzleFlash'):
        for name,tris in parts[part].items():
            parts[part][name]=[[(k5_point(p),(uv[0]*count/(count+1),uv[1])) for p,uv in tri] for tri in tris]
    # Three small, non-emissive white aiming marks seen in K5/DP51 reference photos.
    whiteuv=((count+.5)/(count+1),.5)
    for side in (-1,1):box(pistol,'K5_Rear_white_mark_'+str(side),k5_point((side*.006,.0925,-.0287)),(.0011,.0011,.0003),whiteuv)
    box(pistol,'K5_Front_white_mark',k5_point((0,.0925,.1533)),(.0011,.0011,.0003),whiteuv)
    for name,groups in parts.items():export(RUNTIME/(name+'.obj'),groups)
    # Update floor/shelf versions from the same complete assembly transform.
    for weapon,bodies,magname,scale in [('Rifle',['Rifle','Bolt'],'Magazine',.943/1.070),('Pistol',['Pistol','PistolSlide'],'PistolMagazine',1.)]:
        alltris=[tri for part in bodies+[magname] for tris in parts[part].values() for tri in tris]
        pts=[(-p[1]*scale,p[0]*scale,p[2]*scale) for tri in alltris for p,_ in tri]
        shift=[-(min(p[a] for p in pts)+max(p[a] for p in pts))*.5 for a in range(3)];shift[1]=-.2-min(p[1] for p in pts)
        def world(group,offset=shift):return {name:[[((-p[1]*scale+offset[0],p[0]*scale+offset[1],p[2]*scale+offset[2]),uv) for p,uv in tri] for tri in tris] for name,tris in group.items()}
        merged={name:tris for part in bodies for name,tris in parts[part].items()}
        export(ROOT/'Assets/Models/Items'/('World'+weapon+'.obj'),world(merged))
        export(ROOT/'Assets/Models/Items'/('World'+weapon+'InsertedMagazine.obj'),world(parts[magname]))
        mp=[(-p[1]*scale,p[0]*scale,p[2]*scale) for tris in parts[magname].values() for tri in tris for p,_ in tri]
        ms=[-(min(p[a] for p in mp)+max(p[a] for p in mp))*.5 for a in range(3)];ms[1]=-.2-min(p[1] for p in mp)
        export(ROOT/'Assets/Models/Items'/('WorldPistolMagazine.obj' if weapon=='Pistol' else 'WorldMagazine.obj'),world(parts[magname],ms))
    # Inspect and save the exact runtime surfaces, not a separately drawn approximation.
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene
    mats={}
    for kind in ('K2','Pistol'):
        mat=bpy.data.materials.new(kind);mat.use_nodes=True
        tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(RUNTIME/(kind+'Palette.png')))
        bs=mat.node_tree.nodes.get('Principled BSDF');mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color']);bs.inputs['Roughness'].default_value=.45;mats[kind]=mat
    for part,groups in parts.items():
        for name,tris in groups.items():
            vertices=[p for tri in tris for p,_ in tri];me=bpy.data.meshes.new(name);me.from_pydata(vertices,[],[tuple(range(k,k+3)) for k in range(0,len(vertices),3)]);me.update()
            ob=bpy.data.objects.new(part+'.'+name,me);scene.collection.objects.link(ob);ob['part']=part
            uv=me.uv_layers.new();values=[v for tri in tris for _,v in tri]
            for loop in me.loops:uv.data[loop.index].uv=values[loop.vertex_index]
            me.materials.append(mats['Pistol' if part.startswith('Pistol') else 'K2'])
    scene.render.engine='CYCLES';scene.cycles.samples=24;scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.65,.68,.72,1)
    for name,loc,power in [('Key',(-1,2,-1),300),('Fill',(1,1,1),250)]:
        d=bpy.data.lights.new(name,'AREA');d.energy=power;d.size=2
        ob=bpy.data.objects.new(name,d);scene.collection.objects.link(ob);ob.location=loc
        ob.rotation_euler=(Vector((0,.15,.3))-ob.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.objects.new('SightCamera',bpy.data.cameras.new('SightCamera'));scene.collection.objects.link(cam);scene.camera=cam
    scene.render.resolution_percentage=100;scene.render.resolution_x=1400;scene.render.resolution_y=900
    def aim_camera(target):
        forward=(Vector(target)-cam.location).normalized();right=forward.cross(Vector((0,1,0))).normalized();up=right.cross(forward)
        cam.rotation_euler=Matrix((right,up,-forward)).transposed().to_euler()
    for kind in ('K2','K5'):
        for ob in scene.objects:
            if ob.type=='MESH':ob.hide_render=ob['part'].endswith('MuzzleFlash') or (ob['part'].startswith('Pistol')!=(kind=='K5'))
        rp=Vector(rear if kind=='K2' else k5_point((0,.095,-.024)));fp=Vector(front if kind=='K2' else k5_point((0,.095,.157)))
        for view in ('aim','side','detail'):
            cam.data.type='PERSP' if view=='aim' else 'ORTHO';cam.data.clip_start=.005;cam.data.lens=38
            if view=='aim':cam.location=rp-(fp-rp).normalized()*.18;target=fp
            elif view=='detail':cam.location=rp+Vector((-.12,.12,-.1));target=rp;cam.data.ortho_scale=.12 if kind=='K2' else .07
            else:cam.location=(-1,.5,.3);target=Vector((0,.16,.25) if kind=='K2' else (0,.02,.06));cam.data.ortho_scale=1.12 if kind=='K2' else .25
            aim_camera(target)
            scene.render.filepath=str(OUT/(kind+'-'+view+'.png'));bpy.ops.render.render(write_still=True)
    atlaspath=ROOT/'Assets/UI/items.png';atlas=read(atlaspath);before=atlas.copy();height,width=atlas.shape[:2]
    if not (BACKUP/'items.png').exists():(BACKUP/'items.png').write_bytes(atlaspath.read_bytes())
    scene.render.film_transparent=True;scene.render.image_settings.color_mode='RGBA'
    touched=np.zeros((height,width),dtype=bool)
    for name,cell,wanted in [('rifle',11,{'Rifle','Bolt','Magazine'}),('magazine',12,{'Magazine'}),('pistol',13,{'Pistol','PistolSlide','PistolMagazine'}),('pistol-magazine',14,{'PistolMagazine'})]:
        objects=[]
        for ob in scene.objects:
            if ob.type=='MESH':
                ob.hide_render=ob['part'] not in wanted
                if not ob.hide_render:objects.append(ob)
        points=[ob.matrix_world@Vector(p) for ob in objects for p in ob.bound_box]
        low=Vector(tuple(min(p[a] for p in points) for a in range(3)));high=Vector(tuple(max(p[a] for p in points) for a in range(3)));target=(low+high)*.5
        cam.data.type='ORTHO';cam.location=target+Vector((-1,.25,-.2));aim_camera(target);cam.data.ortho_scale=max(high-low)*1.28
        left=(cell%4)*width//4;top=(cell//4)*height//4;right=(cell%4+1)*width//4;bottom=(cell//4+1)*height//4
        scene.render.resolution_x=right-left;scene.render.resolution_y=bottom-top
        path=OUT/('inventory-'+name+'.png');scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
        pixels=read(path);pixels[pixels[:,:,3]==0,:3]=0
        ys,xs=np.nonzero(pixels[:,:,3]>8);assert len(xs) and min(xs)>1 and max(xs)<right-left-2 and min(ys)>1 and max(ys)<bottom-top-2
        atlas[top:bottom,left:right]=pixels;touched[top:bottom,left:right]=True
    assert np.array_equal(atlas[~touched],before[~touched]);write(atlaspath,atlas)
    for ob in scene.objects:
        if ob.type=='MESH':
            ob.hide_render=ob['part'].endswith('MuzzleFlash')
            ob.location.x=.38 if ob['part'].startswith('Pistol') else -.15
    cam.data.type='ORTHO';cam.data.ortho_scale=1.3;cam.location=(-1,1,-1);aim_camera((0,.13,.25))
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'service-sights.blend'))
    report=dict(date='2026-12-02',references=[
        'https://vault.armsdirectory.com/wp-content/uploads/2022/02/18092818/K2OPERATION.pdf',
        'https://www.sntdefense.com/kor/firearms',
        'https://www.sntmotiv.com/eng/business/catalog/defense.pdf?v=260116',
        'https://www.forgottenweapons.com/legacy-of-the-k5-daewoo-dp51-through-lionheart-vulcan-9/'],
        scope='Original exterior game geometry based on reference shapes; not measured engineering dimensions',
        inventory=dict(cells=[11,12,13,14],other_pixels_unchanged=True),
        sights=dict(K2=dict(rear=rear,front=front),K5=dict(rear=list(k5_point((0,.095,-.024))),front=list(k5_point((0,.095,.157))))),
        files={n:hashlib.sha256((RUNTIME/(n+'.obj')).read_bytes()).hexdigest() for n in FILES})
    (OUT/'manifest.json').write_text(json.dumps(report,indent=2),encoding='utf8');print('SIGHTS_COMPLETE',json.dumps(report))

if __name__=='__main__':run()
