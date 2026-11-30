"""Export the approved K2 source to runtime OBJ parts and render its inventory cells.

Run with Blender --background --python Tools/Weapons/install_k2_runtime.py.
Preserves the first pre-install assets in a dated archive. Does not build/run the game.
"""
import bpy
import sys
import math
import json
import shutil
import hashlib
from pathlib import Path
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from png_rgba import read,write

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'Assets/ArtSource/Weapons/K2'
RUNTIME=ROOT/'Assets/Models/Weapons'
ARCHIVE=ROOT/'Assets/_Archive/Weapons/BeforeK2-2026-11-21'
ARCHIVE.mkdir(parents=True,exist_ok=True)
for name in ('Rifle.obj','Magazine.obj','Bolt.obj','MuzzleFlash.obj'):
    if not (ARCHIVE/name).exists():shutil.copy2(RUNTIME/name,ARCHIVE/name)
atlas_path=ROOT/'Assets/UI/items.png'
if not (ARCHIVE/'items.png').exists():shutil.copy2(atlas_path,ARCHIVE/'items.png')
atlas=read(atlas_path)
before=atlas.copy()
bpy.ops.wm.open_mainfile(filepath=str(SOURCE/'K2.blend'))
scene=bpy.context.scene
scene.frame_set(1)
deps=bpy.context.evaluated_depsgraph_get()
parts={'Rifle':[],'Magazine':[],'Bolt':[]}
for o in scene.objects:
    if o.type!='MESH':continue
    if o.parent==bpy.data.objects['K2_MAGAZINE']:parts['Magazine'].append(o)
    elif o.parent==bpy.data.objects['K2_BODY']:
        parts['Bolt' if o.name in ('Charging_handle_stem','Charging_handle_knob') else 'Rifle'].append(o)
materials=sorted({o.data.materials[0].name for group in parts.values() for o in group})
assert len(materials)<=16
palette=np.full((32,32*len(materials),4),255,dtype=np.uint8)
for i,name in enumerate(materials):
    color=np.array(bpy.data.materials[name].diffuse_color[:3])
    srgb=np.where(color<=.0031308,color*12.92,1.055*np.power(color,1/2.4)-.055)
    palette[:,i*32:(i+1)*32,:3]=np.rint(srgb*255).astype(np.uint8)
write(RUNTIME/'K2Palette.png',palette)

# Keep the existing shoulder anchor and ModelMatrix scale contract.
SCALE=1.070/1.0115
def point(p):return Vector((p.y*SCALE,p.z*SCALE+.100,p.x*SCALE+.4965*SCALE-.320))
def direction(n):return Vector((n.y,n.z,n.x)).normalized()
report={'source':'Assets/ArtSource/Weapons/K2/K2.blend','source_sha256':hashlib.sha256((SOURCE/'K2.blend').read_bytes()).hexdigest(),'date':'2026-11-21','authorization':'User requested replacing in-game rifle/magazine and images with this model','normalization':{'scale':SCALE,'source_axes':'+X forward +Z up','runtime_axes':'+Z forward +Y up','runtime_model_scale':.943/1.070},'parts':{},'game_build_and_execution':'Not performed'}
for name,objects in parts.items():
    lines=['# K2 source exterior; +Y up, +Z muzzle; common assembly origin.']
    lines += [f'vt {(i+.5)/len(materials):.8f} 0.5' for i in range(len(materials))]
    vi,ni,count,skipped=0,0,0,0
    points=[]
    for o in objects:
        ev=o.evaluated_get(deps);data=ev.to_mesh();data.calc_loop_triangles()
        lines.append('o '+o.name.replace(' ','_'))
        for v in data.vertices:
            p=point(ev.matrix_world@v.co);points.append(tuple(p))
            lines.append(f'v {p.x:.8f} {p.y:.8f} {p.z:.8f}')
        normals=ev.matrix_world.to_3x3().inverted().transposed()
        for triangle in data.loop_triangles:
            a,b,c=(data.vertices[i].co for i in triangle.vertices)
            geometric_normal=(b-a).cross(c-a)
            if geometric_normal.length_squared<1e-24:
                skipped+=1
                continue
            face=[]
            uv=materials.index(data.materials[data.polygons[triangle.polygon_index].material_index].name)+1
            for loop_index in triangle.loops:
                corner_normal=data.corner_normals[loop_index].vector
                if corner_normal.length_squared<.1:corner_normal=geometric_normal.normalized()
                n=direction(normals@corner_normal)
                lines.append(f'vn {n.x:.8f} {n.y:.8f} {n.z:.8f}')
                ni+=1
                face.append(f'{vi+data.loops[loop_index].vertex_index+1}/{uv}/{ni}')
            lines.append('f '+' '.join(face));count+=1
        vi+=len(data.vertices);ev.to_mesh_clear()
    (RUNTIME/f'{name}.obj').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    assert all(math.isfinite(n) for p in points for n in p)
    report['parts'][name]={'objects':[o.name for o in objects],'vertices':vi,'triangles':count,'degenerate_triangles_omitted':skipped,'bounds':[np.min(points,axis=0).tolist(),np.max(points,axis=0).tolist()]}

# Preserve the muzzle effect geometry, relocating its origin to the new K2 muzzle.
flash=[]
for line in (ARCHIVE/'MuzzleFlash.obj').read_text().splitlines():
    if line.startswith('v '):
        x,y,z=map(float,line.split()[1:4]);y+=.047*SCALE+.100-.110;z+=.750-.741573
        line=f'v {x:.8f} {y:.8f} {z:.8f}'
    flash.append(line)
(RUNTIME/'MuzzleFlash.obj').write_text('\n'.join(flash)+'\n',encoding='utf-8')

# Render only the same source meshes installed above; omit the review floor.
bpy.data.objects['Review_ground'].hide_render=True
scene.render.film_transparent=True
scene.render.image_settings.color_mode='RGBA'
scene.render.image_settings.color_depth='8'
scene.cycles.samples=48
camera=scene.camera
height,width=atlas.shape[:2]
rects={'Rifle':(3*width//4,2*height//4,width,3*height//4),'Magazine':(0,3*height//4,width//4,height)}
for name,(left,top,right,bottom) in rects.items():
    for group,objects in parts.items():
        for o in objects:o.hide_render=name=='Magazine' and group!='Magazine'
    camera.location=(.20,-2,.40) if name=='Rifle' else (.24,-1,.05)
    target=Vector((.005,0,-.04) if name=='Rifle' else (-.004,0,-.115))
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale=1.30 if name=='Rifle' else .24
    scene.render.resolution_x=right-left;scene.render.resolution_y=bottom-top;scene.render.resolution_percentage=100
    path=SOURCE/'renders'/('inventory-'+name.lower()+'.png')
    scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
    pixels=read(path)
    # Preserve the render's cutout alpha; UI panel colors show through the background.
    pixels[pixels[:,:,3]==0,:3]=0
    atlas[top:bottom,left:right]=pixels
    ys,xs=np.nonzero(pixels[:,:,3]>8)
    assert len(xs)>0 and min(xs)>1 and max(xs)<right-left-2 and min(ys)>1 and max(ys)<bottom-top-2, 'Clipped inventory silhouette'
mask=np.zeros((height,width),dtype=bool)
for l,t,r,b in rects.values():mask[t:b,l:r]=True
assert np.array_equal(atlas[~mask],before[~mask]),'Untouched inventory cells changed'
write(atlas_path,atlas)
assert np.array_equal(read(atlas_path),atlas),'PNG save changed decoded pixels'
report['atlas']={'dimensions':[width,height],'rects':rects,'other_pixels_unchanged':True,'images':'Direct Cycles RGBA cutouts from installed Blender source','alpha':'Preserved render alpha in rifle and magazine cells; other cells unchanged','sha256':hashlib.sha256(atlas_path.read_bytes()).hexdigest()}
report['files']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [*(RUNTIME/f'{name}.obj' for name in parts),RUNTIME/'MuzzleFlash.obj',RUNTIME/'K2Palette.png']}
(SOURCE/'runtime-install.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
provenance=json.loads((SOURCE/'provenance.json').read_text(encoding='utf-8'))
provenance['exports']='Installed runtime OBJ parts and base-color palette; see runtime-install.json. Game execution unverified.'
(SOURCE/'provenance.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
review_path=SOURCE/'review/package/milestone-reviews.json'
reviews=json.loads(review_path.read_text(encoding='utf-8'))
reviews['form']={'status':'approved','approvedBy':'user','approvedAt':'2026-11-21','sourceSha256':report['source_sha256'],'evidence':['../../runtime-install.json'],'notes':'User explicitly requested replacing the in-game rifle/magazine with this source model after reviewing its renders. Approval applies to this standalone asset, not a room. Runtime acceptance is pending.'}
review_path.write_text(json.dumps(reviews,indent=2),encoding='utf-8')
print('K2_INSTALLED',json.dumps(report))
