"""Export the user-approved Blender city to chunked runtime meshes/collision.

Runs in Blender. Exact axis-aligned source solids are split at their evaluated
vertex planes, preserving Boolean door/window/stair apertures in box collision.
No network services or generated stand-ins are used.
"""
import bpy
import bmesh
import runpy
import json
import math
import struct
import hashlib
from collections import defaultdict
from pathlib import Path
from mathutils import Vector
from mathutils import Matrix
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'Assets/ArtSource/Environment/CoastalCity20261211'
TARGET=ROOT/'Assets/Models/CoastalCity'
MAP=ROOT/'Assets/Maps/IndustrialZone'


def game(v):return Vector((v.x,v.z,-v.y))


def bounds(ob):
    p=[game(ob.matrix_world@v.co) for v in ob.data.vertices]
    return Vector(tuple(min(v[i] for v in p) for i in range(3))),Vector(tuple(max(v[i] for v in p) for i in range(3)))


def collision(ob):
    if ob.type!='MESH':return []
    role=ob.get('role','')
    if role in ['terrain','road','landmark-draft','guard-booth']:return []
    # Small decorative rods do not turn the player corridor into a solid prism.
    if role=='fixture' and any(s in ob.name for s in ['frame_','antenna','barb','stake','foot','entry_jamb','entry_header']):return []
    lo,hi=bounds(ob)
    if min(hi-lo)<.004:return []
    if ob.name.startswith('canvas_end'):
        # Sloped gables are not orthogonal; their whole AABB would seal the
        # visible 2.4 x 2.6m Boolean doorway in every tent variant.
        return [(Vector((lo.x,lo.y,lo.z)),Vector((-1.2,hi.y,hi.z))),
                (Vector((1.2,lo.y,lo.z)),Vector((hi.x,hi.y,hi.z))),
                (Vector((-1.2,2.6,lo.z)),Vector((1.2,hi.y,hi.z)))]
    vertices=[ob.matrix_world@v.co for v in ob.data.vertices]
    mesh=ob.data
    # Only orthogonal wall/slab Booleans need decomposition; simple furniture
    # and slender handrails get conservative bounds, never the entire building.
    orthogonal=all(max(abs(n) for n in p.normal)>.999 for p in mesh.polygons)
    if not orthogonal:return [(lo,hi)]
    axes=[sorted({round(v[i],5) for v in vertices}) for i in range(3)]
    if math.prod(len(a)-1 for a in axes)>50000:raise ValueError('Unexpected subdivision '+ob.name)
    tree=BVHTree.FromPolygons(vertices,[tuple(p.vertices) for p in mesh.polygons],all_triangles=False)
    result=[]
    for ix in range(len(axes[0])-1):
        for iy in range(len(axes[1])-1):
            for iz in range(len(axes[2])-1):
                low=Vector((axes[0][ix],axes[1][iy],axes[2][iz]))
                high=Vector((axes[0][ix+1],axes[1][iy+1],axes[2][iz+1]))
                if min(high-low)<.004:continue
                center=(low+high)*.5
                hit,normal,_,_=tree.ray_cast(center,Vector((.937,.271,.217)).normalized(),1000)
                if hit is not None and normal.dot(hit-center)>0:
                    points=[game(Vector((x,y,z))) for x in [low.x,high.x] for y in [low.y,high.y] for z in [low.z,high.z]]
                    result.append((Vector(tuple(min(v[i] for v in points) for i in range(3))),Vector(tuple(max(v[i] for v in points) for i in range(3)))))
    return result


def main():
    d=json.loads((SOURCE/'city-design.json').read_text(encoding='utf-8'))
    # Guards follow the revised junction islands and harbour rather than the old sketch.
    guards=[]
    for cid,places in [('CP_MAIN',[(-5.3,15),(5.3,15)]),('CP3',[(-5.3,-9),(5.3,9)]),('CP4',[(-5.3,-9),(5.3,9)]),('CP8',[(-5.3,-9),(5.3,9)]),('CP7',[(-4,5),(4,5)])]:
        cp=next(c for c in d['checkpoints'] if c['id']==cid);a=math.radians(cp['yaw'])
        for x,z in places:
            p=[cp['position'][0]+x*math.cos(a)+z*math.sin(a),0,cp['position'][2]-x*math.sin(a)+z*math.cos(a)]
            guards.append(dict(id=f'guard_{len(guards)+1:02}',position=p,pixel=[(p[0]+250)*697/500+37,(p[2]+360)*1009/720+33],role='checkpoint_guard',checkpoint=cid,patrolRadiusMeters=8,minimumPlayerSeparationMeters=45))
    d['scavs']=guards
    (SOURCE/'city-design.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    author=bpy.data.scenes.get('CITY_AssetAuthoring_DRAFT')
    if not author:raise ValueError('Open the approved coastal-city-source.blend first')
    collections={a:bpy.data.collections[a] for a in ['facade_closed','shop_lobby','house_explore','military_tent_24','military_tent_command','military_tent_storage','barbed_wire','jersey_barrier']}
    instances=json.loads((SOURCE/'room-layout.json').read_text(encoding='utf-8'))['instances']
    for b in d['specialBuildings']:
        w,h,depth=b['dimensionsMeters'];scale=[w/24,h/4.16,depth/16]
        instances.append(dict(id=b['id'],assetId='shop_lobby',position=b['position'],rotationDegrees=[0,b['yaw'],0],scale=scale))
        plan=bpy.data.collections['DraftCityPlan']
        original=plan.objects.get(b['id'])
        if original:original.hide_render=True
        if not plan.objects.get(b['id']+'_walkin'):
            ob=bpy.data.objects.new(b['id']+'_walkin',None);ob.instance_type='COLLECTION';ob.instance_collection=collections['shop_lobby']
            ob.location=Vector((b['position'][0],-b['position'][2],b['position'][1]));ob.rotation_euler.z=math.radians(b['yaw']);ob.scale=(scale[0],scale[2],scale[1]);plan.objects.link(ob)
        floor=.18*scale[1]
        if floor>.28:
            builder=runpy.run_path(str(ROOT/'Tools/Environment/build_coastal_city_preview.py'),run_name='entry_steps')
            builder['MATERIALS']['concrete']=bpy.data.materials['concrete']
            for side in [-1,1]:
                name=f'{b["id"]}_entry_step_{side}'
                if plan.objects.get(name):continue
                z=side*(depth/2+.45);size=((4 if side<0 else 2.4)*scale[0]+.8,floor/2,.6)
                ob=builder['box'](name,(0,floor/4,z),size,'concrete',plan,'facility')
                a=math.radians(b['yaw']);ob.location=Vector((b['position'][0],-b['position'][2],b['position'][1]));ob.rotation_euler.z=a
                ob['runtime_box']=[b['position'][0]+z*math.sin(a),floor/4,b['position'][2]+z*math.cos(a),*size,b['yaw']]
    groups=defaultdict(bytearray);boxes=[];source_boxes={}
    for aid,col in collections.items():
        if aid=='facade_closed':source_boxes[aid]=[(Vector((-11,-.01,-9)),Vector((11,10.68,9)))];continue
        if aid=='barbed_wire':source_boxes[aid]=[(Vector((-2,0,-.65)),Vector((2,1.2,.65)))];continue
        source_boxes[aid]=[b for ob in col.objects for b in collision(ob)]
    def add_mesh(ob,position=(0,0,0),yaw=0,scale=(1,1,1)):
        if ob.type!='MESH':return
        mesh=ob.data;mesh.calc_loop_triangles();angle=math.radians(yaw);c,s=math.cos(angle),math.sin(angle)
        def rotate(p):return Vector((p.x*c+p.z*s,p.y,-p.x*s+p.z*c))
        normal_matrix=ob.matrix_world.to_3x3().inverted().transposed()
        for tri in mesh.loop_triangles:
            material=mesh.materials[tri.material_index] if mesh.materials else None
            color=tuple(material.diffuse_color[:3]) if material else (.45,.45,.4)
            # Match the actual node colour, which can differ from viewport colour.
            if material and material.use_nodes:
                node=next((n for n in material.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
                if node:color=tuple(node.inputs['Base Color'].default_value[:3])
            points=[]
            for index in tri.vertices:
                p=game(ob.matrix_world@mesh.vertices[index].co)
                p=rotate(Vector(tuple(p[i]*scale[i] for i in range(3))))+Vector(position);points.append(p)
            center=sum(points,Vector())/3
            distant=ob.name=='connected_land_mountain_range';tile=512 if distant else 64;offset=10000 if distant else 0
            key=(offset+math.floor(center.x/tile),offset+math.floor(center.z/tile),*(round(v*255) for v in color))
            for corner,p in enumerate(points):
                normal=mesh.corner_normals[tri.loops[corner]].vector if mesh.polygons[tri.polygon_index].use_smooth else tri.normal
                n=game(normal_matrix@normal)
                n=rotate(Vector(tuple(n[i]/scale[i] for i in range(3)))).normalized()
                groups[key].extend(struct.pack('<8f',*p,*n,p.x*.1,p.z*.1))
    for inst in instances:
        aid=inst['assetId'];scale=inst.get('scale',[1,1,1]);p=inst['position'];yaw=inst['rotationDegrees'][1]
        for ob in collections[aid].objects:add_mesh(ob,p,yaw,scale)
        angle=math.radians(yaw);c,s=math.cos(angle),math.sin(angle)
        for lo,hi in source_boxes[aid]:
            center=(lo+hi)*.5;center=Vector(tuple(center[i]*scale[i] for i in range(3)))
            center=Vector((center.x*c+center.z*s,center.y,-center.x*s+center.z*c))+Vector(p)
            size=Vector(tuple((hi[i]-lo[i])*scale[i] for i in range(3)))
            boxes.append((*center,*size,yaw))
    # Ground, coast, roads, hills and review landmark masses from the same scene.
    plan=bpy.data.collections.get('DraftCityPlan')
    if not plan:raise ValueError('Missing approved city plan')
    for ob in plan.objects:
        if ob.type=='MESH' and ob.get('role') not in ['landmark-draft','preview-water']:
            if ob.get('role') in ['terrain','road'] and sum(p.normal.z for p in ob.data.polygons)<0:
                bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.reverse_faces(bm,faces=list(bm.faces));bm.to_mesh(ob.data);bm.free();ob.data.update()
            add_mesh(ob)
            if 'runtime_box' in ob:boxes.append(tuple(ob['runtime_box']))
            if ob.get('runtime_decompose'):
                proxy=ob.copy();proxy.matrix_world=Matrix.Identity(4)
                for lo,hi in collision(proxy):
                    center=(lo+hi)*.5;center=game(ob.matrix_world@Vector((center.x,-center.z,center.y)))
                    boxes.append((*center,*(hi-lo),math.degrees(ob.rotation_euler.z)))
                bpy.data.objects.remove(proxy,do_unlink=True)
    TARGET.mkdir(parents=True,exist_ok=True)
    binary=bytearray(b'TKCITY01')+struct.pack('<I',len(groups))
    for key,data in sorted(groups.items()):
        binary.extend(struct.pack('<3fI',*(v/255 for v in key[2:]),len(data)//32));binary.extend(data)
    (TARGET/'city.bin').write_bytes(binary)
    (MAP/'coastal-collision.layout').write_text('COLLISION 1\n'+''.join('box '+' '.join(f'{v:.6f}' for v in b)+'\n' for b in boxes),encoding='utf-8')
    lines=['COASTAL 1']
    for tag,points in [('land',d['landPixels']),('shore',d['shorelinePixels'])]:
        for x,z in points:lines.append(f'{tag} {(x-37)*500/697-250:.6f} {(z-33)*720/1009-360:.6f}')
    if d.get('naturalNeighborhoodHills'):
        for h in d['naturalNeighborhoodHills']:lines.append(f'hill {h["x"]} {h["z"]} {h["rx"]} {h["rz"]} {h["height"]} 0')
    else:
        for i,(x,z,rx,rz) in enumerate(d['hillsPixels']):lines.append(f'hill {(x-37)*500/697-250:.6f} {(z-33)*720/1009-360:.6f} {rx*500/697:.6f} {rz*720/1009:.6f} {d.get("hillHeightsMeters",[4,4])[i]} 0')
    for x,z,rx,rz,h in d.get('mountainGateHills',[]):lines.append(f'hill {x} {z} {rx} {rz} {h} -0.08')
    for e in d['exits']:
        for a,b in e['windows']:lines.append(f'exit {e["id"]} {a} {b}')
    for b in d['buildings']:
        if b['type']==1:continue
        p=b['position'];sx=b.get('footprintScale',1)
        lines.append('walkin '+b['id']+' '+' '.join(map(str,[*p,b['yaw'],sx,b['type'],.18])))
    for b in d['specialBuildings']:lines.append('walkin '+b['id']+' '+' '.join(map(str,[*b['position'],b['yaw'],b['dimensionsMeters'][0]/24,2,.18*b['dimensionsMeters'][1]/4.16])))
    (MAP/'coastal.layout').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    poi=['LAYOUT 2','# Approved coastal city; source: ArtSource/Environment/CoastalCity20261211']
    def point(kind,id,p,yaw=0,prefab=''):
        poi.append(f'poi {kind} {id} '+' '.join(f'{v:.6f}' for v in p)+f' {yaw:.6f}'+(' '+prefab if prefab else ''))
    for s in d['spawns']:point('spawn',s['id'],s['position'],d['checkpoints'][0]['yaw'])
    for e in d['exits']:point('exit',e['id'],e['position'],e.get('yaw',0),e.get('prefab',''))
    for b in d['buildings']:point('building',b['id'],b['position'],b['yaw'],b['assetId'])
    for t in d['tents']:point('military_tent',t['id'],t['position'],t['yaw'],t['assetId'])
    for t in d.get('checkpointIslands',[]):point('military_tent',t['id'],t['position'],t['yaw'],t['assetId'])
    for b in d['specialBuildings']:point('power_plant' if b['id']=='plant' else 'building',b['id'],b['position'],b['yaw'],'shop_lobby')
    for cp in d['checkpoints']:point('checkpoint_main' if cp['main'] else 'checkpoint_minor',cp['id'],cp['position'],cp['yaw'])
    for s in d['scavs']:point('enemy_spawn',s['id'],s['position'],d['checkpoints'][0]['yaw'])
    # Fine rectangles at each accessible lot, before the outer forest fallback.
    for b in d['buildings']:
        if b['type']==1:continue
        x,_,z=b['position'];kind='commercial' if b['type']==2 else 'residential'
        poi.append(f'region {b["id"]} {kind} {x-13} {z-13} {x+13} {z+13}')
    for t in d['tents']:
        x,_,z=t['position'];poi.append(f'region {t["id"]} military {x-10} {z-10} {x+10} {z+10}')
    poi.append('region forest forest -250 -360 250 360')
    (MAP/'locations.layout').write_text('\n'.join(poi)+'\n',encoding='utf-8')
    route=d.get('endingRouteLocal',[[0,0,2],[0,0,-6],[0,0,-20],[-8,0,-38],[-22,0,-52]])
    (MAP/'checkpoint.route').write_text('ROUTE 1\n'+''.join('point '+' '.join(map(str,p))+'\n' for p in route),encoding='utf-8')
    report=dict(source='coastal-city-source.blend',groups=len(groups),triangles=sum(len(v)//96 for v in groups.values()),colliders=len(boxes),bytes=len(binary),sha256=hashlib.sha256(binary).hexdigest(),sourceColliderCounts={k:len(v) for k,v in source_boxes.items()},approval='User: 인게임에 반영 (2026-12-11)',runtimeVerified=False)
    (SOURCE/'runtime/export-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE/'coastal-city-source.blend'),copy=True)
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
