"""Blender background: fit existing inventory garments to the approved runtime bodies.

Preserves body topology, joints and palette; only the requested female chest-front
depth is softened locally. Stores a separate editable
wardrobe.blend; characters.blend is never opened or overwritten. No game launch.
"""
import bpy, json, math, struct, hashlib, sys
from pathlib import Path
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_six_head_runtime import png_palette
from audit_six_head_runtime import load_mesh
from underwear_shape import fit_thong

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'Assets/ArtSource/Characters/SixHead'
BASE=ROOT/'Assets/Models/Player'
BACKUP=ROOT/'.build/wardrobe-sights-20261202/before-wardrobe'
COLORS=[(.15,.21,.12,1),(.12,.16,.10,1),(.035,.045,.055,1),(.028,.032,.04,1),
        (.09,.12,.065,1),(.11,.15,.075,1),(.018,.022,.017,1),(.055,.065,.075,1)]
TAG_SLOT={1:0,2:1,3:2,4:3,6:4,7:5,8:6,10:7}

def interpolate(a,b,t):
    out=[a[i]+(b[i]-a[i])*t for i in range(8)]
    weights={}
    for v,m in ((a,1-t),(b,t)):
        for j,w in zip(v[8:12],v[12:16]):weights[j]=weights.get(j,0)+w*m
    pairs=sorted(weights.items(),key=lambda p:-p[1])[:4];total=sum(w for _,w in pairs)
    out += [j for j,_ in pairs]+[0]*(4-len(pairs))
    out += [w/total for _,w in pairs]+[0.]*(4-len(pairs))
    return out+[0]

def clip(poly,axis,value,above):
    result=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        ina=(a[axis]>=value) if above else (a[axis]<=value)
        inb=(b[axis]>=value) if above else (b[axis]<=value)
        if ina:result.append(a)
        if ina!=inb:result.append(interpolate(a,b,(value-a[axis])/(b[axis]-a[axis])))
    return result

def run():
    BACKUP.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((SOURCE/'runtime-manifest.json').read_text(encoding='utf8'))
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene;scene.world.color=(.28,.28,.28)
    report=[]
    for ri,entry in enumerate(manifest['characters']):
        role=entry['role'];path=BASE/role/'character.mesh';original=BACKUP/(role+'.mesh')
        if not original.exists():
            raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=entry['sha256']:
                # Reconstruct the approved body from a previous wardrobe export.
                nj,nv,ni=struct.unpack_from('<III',raw,8);start=20
                for _ in range(nj):length,=struct.unpack_from('<I',raw,start);start+=4+length+16
                bodycount=entry['vertices'];bodyindices=entry['triangles']*3
                header=bytearray(raw[:start]);struct.pack_into('<III',header,8,nj,bodycount,bodyindices)
                raw=bytes(header)+raw[start:start+bodycount*68]+raw[start+nv*68:start+nv*68+bodyindices*4]
            assert hashlib.sha256(raw).hexdigest()==entry['sha256'], 'Cannot reconstruct the approved base body'
            original.write_bytes(raw)
        joints,verts,indices=load_mesh(original)
        basebytes=original.read_bytes()
        assert hashlib.sha256(basebytes).hexdigest()==entry['sha256'], 'Body backup differs from the approved export manifest'
        basecount=len(verts);new=[];counts={};offset=0
        edited_vertices=[]
        if role not in ('KoreanSurvivor','GoldenMerchant'):
            def smooth(a,b,x):
                t=max(0,min(1,(x-a)/(b-a)));return t*t*(3-2*t)
            for obj in entry['objects']:
                if '.Torso' in obj['name']:
                    for vi in range(offset,offset+obj['vertices']):
                        v=list(verts[vi]);x,y,z=v[:3]
                        weight=smooth(119,124,y)*(1-smooth(140,146,y))*(1-smooth(18,22,abs(x)))
                        if z>10.5 and weight>0:
                            rounded=10.5+4.0*math.tanh((z-10.5)/4.0)
                            v[2]=struct.unpack('<f',struct.pack('<f',z+(rounded-z)*weight))[0]
                            if v[2]!=z:verts[vi]=v;edited_vertices.append(vi)
                offset+=obj['vertices']
            edited=set(edited_vertices)
            for i in range(0,basecount,3):
                if any(j in edited for j in range(i,i+3)):
                    tri=[list(v) for v in verts[i:i+3]]
                    normal=(Vector(tri[1][:3])-Vector(tri[0][:3])).cross(Vector(tri[2][:3])-Vector(tri[0][:3])).normalized()
                    for j,v in enumerate(tri):v[3:6]=normal[:];verts[i+j]=v
        offset=0
        source_objects=[]
        for obj in entry['objects']:
            count=obj['vertices'];source_objects.append((obj['name'],verts[offset:offset+count]));offset+=count
        assert offset==basecount
        def shell(tag,parts,lo,hi,expand,limit=None):
            start=len(new)
            for name,vs in source_objects:
                if not any('.'+part in name for part in parts):continue
                centre=Vector(((min(v[0] for v in vs)+max(v[0] for v in vs))*.5,0,0))
                arm='.Arm.' in name
                cy=(min(v[1] for v in vs)+max(v[1] for v in vs))*.5
                for k in range(0,len(vs),3):
                    poly=[list(v) for v in vs[k:k+3]]
                    poly=clip(poly,1,lo,True);poly=clip(poly,1,hi,False)
                    if limit is not None:
                        poly=clip(poly,0,-limit,True);poly=clip(poly,0,limit,False)
                    if len(poly)<3:continue
                    for i in range(1,len(poly)-1):
                        tri=[poly[0][:],poly[i][:],poly[i+1][:]]
                        for v in tri:
                            if arm:
                                radial=Vector((0,v[1]-cy,v[2]))
                            else:radial=Vector((v[0]-centre.x,0,v[2]))
                            if radial.length>1e-6:radial.normalize()
                            for axis in range(3):v[axis]+=radial[axis]*expand
                            if '.Foot.' in name:v[1]=max(.15,v[1]+.15)
                            v[:3]=struct.unpack('<3f',struct.pack('<3f',*v[:3]))
                            v[6]=(TAG_SLOT[tag]+.5)/8;v[7]=.5;v[16]=tag
                        n=(Vector(tri[1][:3])-Vector(tri[0][:3])).cross(Vector(tri[2][:3])-Vector(tri[0][:3]))
                        if n.length<1e-4:continue
                        n.normalize()
                        for v in tri:v[3:6]=n[:];new.append(v)
            counts[str(tag)]=counts.get(str(tag),0)+(len(new)-start)//3
        shell(1,['Torso'],105,147,1.1)
        shell(1,['Arm.'],0,200,1.0,43)
        merchant=role=='GoldenMerchant'
        shell(2,['Torso','Leg.'],7.5 if merchant else 12,108,.85)
        if not merchant:
            shell(3,['Torso'],119,144,.65)
            shell(4,['Torso','Leg.'],85 if role=='KoreanSurvivor' else 89,105,.4)
            if role != 'KoreanSurvivor':
                fitted = fit_thong([v for v in new if v[16] == 4])
                new[:] = [v for v in new if v[16] != 4] + fitted
                counts['4'] = len(fitted)//3
            shell(6,['Torso'],115,143,2.2)
            shell(10,['Torso','Leg.'],80,108,.85)
        shell(8,['Foot.'] if merchant else ['Foot.','Leg.'],0,8.5 if merchant else 25,1.2)
        # A separate low-poly helmet dome weighted to the same head as the hair.
        head=next(i for i,j in enumerate(joints) if j['name']=='Head')
        rings=[]
        for r in range(7):
            angle=(math.pi*.54)*r/6
            rings.append([(15.4*math.sin(angle)*math.cos(i*math.tau/32),
                           168+16.0*math.cos(angle),15.4*math.sin(angle)*math.sin(i*math.tau/32)) for i in range(32)])
        start=len(new)
        for r in range(0 if merchant else 6):
            for i in range(32):
                a,b,c,d=rings[r][i],rings[r+1][i],rings[r+1][(i+1)%32],rings[r][(i+1)%32]
                for tri in ((a,b,c),(a,c,d)):
                    n=(Vector(tri[1])-Vector(tri[0])).cross(Vector(tri[2])-Vector(tri[0]))
                    if n.length<1e-8:continue
                    n.normalize()
                    if n.dot(Vector(tri[0])-Vector((0,168,0)))<0:tri=tri[::-1];n=-n
                    for p in tri:new.append([*p,*n,(TAG_SLOT[7]+.5)/8,.5,head,0,0,0,1.,0.,0.,0.,7])
        counts['7']=(len(new)-start)//3
        assert all(counts.get(str(t),0)>0 for t in ((1,2,8) if merchant else TAG_SLOT))
        # Keep the original header/joints and base vertex records byte-for-byte.
        vertex_start=20+sum(4+len(j['name'].encode('ascii'))+16 for j in joints)
        header=bytearray(basebytes[:vertex_start]);struct.pack_into('<III',header,8,len(joints),basecount+len(new),len(indices)+len(new))
        payload=bytes(header)+b''.join(struct.pack('<8f4I4fI',*v) for v in verts)
        payload+=b''.join(struct.pack('<8f4I4fI',*v) for v in new)
        payload+=struct.pack('<'+'I'*(len(indices)+len(new)),*indices,*range(basecount,basecount+len(new)))
        path.write_bytes(payload)
        colors=list(COLORS)
        if merchant:colors[0]=(.025,.04,.065,1);colors[1]=(.09,.065,.045,1)
        png_palette(BASE/role/'equipment.png',colors)
        bone_ids={j['name']:i for i,j in enumerate(joints)}
        (BASE/role/'surface.coverage').write_text('TKSHELL1 '+str(int(role in ('KoreanSurvivor','GoldenMerchant')))+' '+
            ('8.5 7.5 ' if merchant else '25 12 ')+
            ' '.join(str(bone_ids[n]) for n in ('Head','Neck','LeftUpLeg','RightUpLeg'))+' '+
            str(next((i for i,j in enumerate(joints) if j['name'].startswith('Hair.')),len(joints)))+'\n',encoding='ascii')
        # Save an editable, weighted copy of every actual exported surface.
        for tag,records in [(0,verts)]+[(t,[v for v in new if v[16]==t]) for t in TAG_SLOT]:
            if not records:continue
            me=bpy.data.meshes.new(role+'.'+str(tag));coords=[(v[0]*.01,-v[2]*.01,v[1]*.01) for v in records]
            me.from_pydata(coords,[],[tuple(range(k,k+3)) for k in range(0,len(records),3)]);me.update()
            ob=bpy.data.objects.new(role+'.'+str(tag),me);scene.collection.objects.link(ob);ob.location.x=(ri-2)*1.2
            uv=me.uv_layers.new()
            for loop in me.loops:uv.data[loop.index].uv=records[loop.vertex_index][6:8]
            mat=bpy.data.materials.new(ob.name);mat.use_nodes=True
            tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(BASE/role/('character.png' if tag==0 else 'equipment.png')),check_existing=True)
            bs=mat.node_tree.nodes.get('Principled BSDF');mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color']);bs.inputs['Roughness'].default_value=.8;me.materials.append(mat)
            for j,joint in enumerate(joints):
                group=ob.vertex_groups.new(name=joint['name'])
                for vi,v in enumerate(records):
                    w=sum(w for index,w in zip(v[8:12],v[12:16]) if index==j)
                    if w>0:group.add([vi],w,'REPLACE')
            ob['garment']=tag;ob['role']=role
            ob.hide_render=tag in (3,4,10)
        report.append(dict(role=role,base_vertices_preserved=basecount,chest_vertices_softened=len(edited_vertices),
            chest_vertex_indices=edited_vertices,body_edit='Only female torso-front chest depth is softly capped; face, hair, joints, weights and other positions unchanged',garment_triangles=counts,
            before_sha256=hashlib.sha256(basebytes).hexdigest(),after_sha256=hashlib.sha256(payload).hexdigest(),
            backpack='Existing posed procedural mesh in CharacterVisual; not embedded twice'))
    scene.render.engine='CYCLES';scene.cycles.samples=16;scene.render.resolution_percentage=100
    scene.render.resolution_x=2400;scene.render.resolution_y=1100
    scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.55,.55,.55,1)
    for name,loc,power in [('Key',(1,-5,6),1400),('Rim',(-3,3,5),1800)]:
        d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=5
        ob=bpy.data.objects.new(name,d);scene.collection.objects.link(ob);ob.location=loc
        ob.rotation_euler=(Vector((0,0,1))-ob.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.objects.new('WardrobeCamera',bpy.data.cameras.new('WardrobeCamera'));scene.collection.objects.link(cam);scene.camera=cam
    cam.data.type='ORTHO';cam.data.ortho_scale=6.8
    for view,loc in [('front',(0,-12,2.7)),('rear',(0,12,2.7)),('left',(-9,-9,2.7)),('right',(9,-9,2.7))]:
        cam.location=loc;cam.rotation_euler=(Vector((0,0,1))-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(SOURCE/('wardrobe-'+view+'.png'));bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE/'wardrobe.blend'))
    (SOURCE/'wardrobe-manifest.json').write_text(json.dumps(dict(date='2026-12-02',characters=report,source_body='characters.blend unchanged; original runtime bytes backed up',tags={'1':'shirt','2':'trousers','3':'undershirt','4':'underpants or trunks','6':'vest','7':'helmet','8':'boots','10':'hotpants'}),indent=2),encoding='utf8')
    print('WARDROBE_COMPLETE',json.dumps(report))

if __name__=='__main__':run()
