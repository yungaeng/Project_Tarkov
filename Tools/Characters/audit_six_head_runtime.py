"""Static asset audit and Blender preview of the exported runtime bytes.

Reads TKRIG01/TKCHAR08 and samples the licensed idle take with the runtime's
bind-position correction. This is asset inspection, not a game execution test.
"""
import bpy, ctypes as C, json, math, os, struct
from pathlib import Path
from mathutils import Matrix, Vector, Quaternion
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'Assets/Models/Player'
SOURCE=ROOT/'Assets/ArtSource/Characters/SixHead'
ROLES=['KoreanSurvivor','GoldenMerchant','CombatMedic','FacilitiesEngineer','FitnessTrainer']

def load_mesh(path):
    with path.open('rb') as f:
        assert f.read(8)==b'TKCHAR08'
        nj,nv,ni=struct.unpack('<III',f.read(12));assert 0<nj<=256 and ni%3==0
        joints=[]
        for i in range(nj):
            length,=struct.unpack('<I',f.read(4));name=f.read(length).decode('ascii')
            x,y,z,parent=struct.unpack('<3fi',f.read(16));assert -1<=parent<i
            joints.append(dict(name=name,pos=Vector((x,y,z)),parent=parent))
        assert len({j['name'] for j in joints})==nj
        verts=[struct.unpack('<8f4I4fI',f.read(68)) for _ in range(nv)]
        indices=struct.unpack('<'+'I'*ni,f.read(ni*4));assert not f.read()
    for v in verts:
        assert all(math.isfinite(x) for x in v[:8]+v[12:16])
        assert all(0<=j<nj for j in v[8:12])
        assert all(w>=0 for w in v[12:16]) and abs(sum(v[12:16])-1)<1e-5
        assert v[16] in (0,1,2,3,4,6,7,8,10) and 0<=v[6]<=1 and 0<=v[7]<=1
        assert abs(Vector(v[3:6]).length-1)<1e-4
    assert max(indices)<nv and min(v[1] for v in verts)>-.01
    return joints,verts,indices

def idle_tracks():
    class String(C.Structure):_fields_=[('length',C.c_uint),('data',C.c_char*1024)]
    class V(C.Structure):_fields_=[('x',C.c_float),('y',C.c_float),('z',C.c_float)]
    class Q(C.Structure):_fields_=[('w',C.c_float),('x',C.c_float),('y',C.c_float),('z',C.c_float)]
    class VK(C.Structure):_fields_=[('time',C.c_double),('value',V)]
    class QK(C.Structure):_fields_=[('time',C.c_double),('value',Q)]
    class Track(C.Structure):_fields_=[('name',String),('np',C.c_uint),('p',C.POINTER(VK)),('nr',C.c_uint),('r',C.POINTER(QK)),('ns',C.c_uint),('s',C.POINTER(VK))]
    class Anim(C.Structure):_fields_=[('name',String),('duration',C.c_double),('rate',C.c_double),('count',C.c_uint),('tracks',C.POINTER(C.POINTER(Track)))]
    class Scene(C.Structure):_fields_=[('flags',C.c_uint),('root',C.c_void_p),('nm',C.c_uint),('meshes',C.c_void_p),('nmat',C.c_uint),('mats',C.c_void_p),('na',C.c_uint),('anims',C.POINTER(C.POINTER(Anim)))]
    dll=ROOT/'vcpkg_installed/x64-windows/bin';handle=os.add_dll_directory(str(dll));lib=C.CDLL(str(dll/'assimp-vc143-mt.dll'))
    lib.aiCreatePropertyStore.restype=C.c_void_p;lib.aiSetImportPropertyInteger.argtypes=[C.c_void_p,C.c_char_p,C.c_int];lib.aiReleasePropertyStore.argtypes=[C.c_void_p]
    lib.aiImportFileFromMemoryWithProperties.argtypes=[C.c_void_p,C.c_uint,C.c_uint,C.c_char_p,C.c_void_p];lib.aiImportFileFromMemoryWithProperties.restype=C.POINTER(Scene);lib.aiReleaseImport.argtypes=[C.POINTER(Scene)]
    props=lib.aiCreatePropertyStore();lib.aiSetImportPropertyInteger(props,b'IMPORT_FBX_PRESERVE_PIVOTS',0)
    raw=(ROOT/'Assets/Animations/Characters/Imported/Mixamo/idle.fbx').read_bytes();scene=lib.aiImportFileFromMemoryWithProperties(raw,len(raw),0,b'fbx',props);lib.aiReleasePropertyStore(props)
    assert scene and scene.contents.na
    anim=max((scene.contents.anims[i].contents for i in range(scene.contents.na)),key=lambda a:a.count)
    t=.15*(anim.rate or 25);tracks={}
    def sample(keys,count,quaternion=False):
        if not count:return None
        def value(k):return Quaternion((k.value.w,k.value.x,k.value.y,k.value.z)) if quaternion else Vector((k.value.x,k.value.y,k.value.z))
        if t<=keys[0].time:return value(keys[0])
        for i in range(1,count):
            if t<=keys[i].time:
                a,b=keys[i-1],keys[i];alpha=(t-a.time)/(b.time-a.time)
                return value(a).slerp(value(b),alpha) if quaternion else value(a).lerp(value(b),alpha)
        return value(keys[count-1])
    try:
        for i in range(anim.count):
            tr=anim.tracks[i].contents
            tracks[tr.name.data.decode('utf-8').split(':')[-1]]=(sample(tr.p,tr.np),sample(tr.r,tr.nr,True),sample(tr.s,tr.ns))
    finally:lib.aiReleaseImport(scene);handle.close()
    return tracks

def run():
    text=(BASE/'humanoid.rig').read_text().splitlines();assert text[0].startswith('TKRIG01 ')
    nodes=[]
    for line in text[1:]:
        v=line.split();matrix=Matrix([[float(x) for x in v[2+i:6+i]] for i in range(0,16,4)])
        nodes.append(dict(name=v[0],parent=int(v[1]),local=matrix))
    assert int(text[0].split()[1])==len(nodes)
    invroot=nodes[0]['local'].inverted();root=invroot.inverted();tracks=idle_tracks()
    source_scene=bpy.context.scene;scene=bpy.data.scenes.new('Runtime • actual mesh and idle pose')
    bpy.context.window.scene=scene;scene.world=source_scene.world
    report=[]
    try:
        for role,offset in zip(ROLES,[-2.2,-1.1,0,1.1,2.2]):
            joints,verts,indices=load_mesh(BASE/role/'character.mesh');ids={n['name']:i for i,n in enumerate(nodes)}
            localnodes=[dict(n) for n in nodes];targets={}
            jointnodes=[]
            for j in joints:
                if j['name'] not in ids:
                    assert j['name'].startswith('Hair.')
                    ids[j['name']]=len(localnodes);localnodes.append(dict(name=j['name'],parent=jointnodes[j['parent']],local=Matrix.Identity(4)))
                idx=ids[j['name']];targets[idx]=root@j['pos'];jointnodes.append(idx)
            bind=[];animated=[]
            for i,n in enumerate(localnodes):
                loc,rot,scale=n['local'].decompose();original=loc.copy()
                parent=bind[n['parent']] if n['parent']>=0 else Matrix.Identity(4)
                if i in targets:loc=parent.inverted()@targets[i]
                bind.append(parent@Matrix.LocRotScale(loc,rot,scale))
                p,q,sc=tracks.get(n['name'],(None,None,None))
                pos=p+loc-original if p is not None else loc.copy()
                if n['parent']<0 or n['name']=='Hips':pos.x=loc.x;pos.z=loc.z
                ap=animated[n['parent']] if n['parent']>=0 else Matrix.Identity(4)
                animated.append(ap@Matrix.LocRotScale(pos,q or rot,sc or scale))
            palette=[invroot@animated[i]@bind[i].inverted()@root for i in jointnodes]
            coords=[]
            for v in verts:
                p=sum((palette[j]@Vector(v[:3])*w for j,w in zip(v[8:12],v[12:16]) if w),Vector())
                # Keep vertices actor-local like the runtime. Baking the lineup's
                # metre-scale offset into float32 mesh coordinates collapses
                # microscopic existing face triangles during Blender import.
                coords.append((p.x*.01,-p.z*.01,p.y*.01))
            visible_tags={0,1,2,6,7,8}
            me=bpy.data.meshes.new(role+'.Runtime');me.from_pydata(coords,[],[indices[i:i+3] for i in range(0,len(indices),3) if verts[indices[i]][16] in visible_tags]);me.update()
            uv=me.uv_layers.new(name='Palette')
            for loop in me.loops:uv.data[loop.index].uv=verts[loop.vertex_index][6:8]
            ob=bpy.data.objects.new(role+'.Runtime',me);scene.collection.objects.link(ob);ob.location.x=offset
            mat=bpy.data.materials.new(role+'.RuntimePalette');mat.use_nodes=True
            bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(BASE/role/'character.png'),check_existing=False)
            mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color']);bs.inputs['Roughness'].default_value=.78;me.materials.append(mat)
            equipment=BASE/role/'equipment.png'
            if equipment.exists():
                cloth=mat.copy();cloth.name=role+'.Equipment'
                next(n for n in cloth.node_tree.nodes if n.type=='TEX_IMAGE').image=bpy.data.images.load(str(equipment),check_existing=False)
                me.materials.append(cloth)
                for poly in me.polygons:
                    if verts[poly.vertices[0]][16]!=0:poly.material_index=1
            # The exporter stores one flat normal per triangle and fixes winding.
            tiny=[(p.index,p.area,verts[p.vertices[0]][16]) for p in me.polygons if p.area<=1e-12]
            assert not tiny,(role,'collapsed idle triangles',tiny[:8])
            report.append(dict(role=role,vertices=len(verts),triangles=len(indices)//3,joints=len(joints),hair_joints=sum(j['name'].startswith('Hair.') for j in joints),idle_pose_bounds_m=[[min(p[a] for p in coords) for a in range(3)],[max(p[a] for p in coords) for a in range(3)]],weights='normalized',geometry='base body 0; detachable clothing tags 1/2/3/4/6/7/8/10; default outfit shown'))
        for obj in source_scene.objects:
            if obj.type=='LIGHT' or obj.name=='Ground':scene.collection.objects.link(obj)
        cam=bpy.data.objects.new('Runtime.Camera',source_scene.camera.data.copy());scene.collection.objects.link(cam)
        cam.location=(.5,-12,2.9);cam.rotation_euler=(Vector((0,0,.94))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=6.05;scene.camera=cam
        scene.render.resolution_x=2200;scene.render.resolution_y=1050
        scene.render.image_settings.file_format='PNG';scene.render.filepath=str(SOURCE/'runtime-idle-preview.png')
        bpy.ops.render.render(write_still=True)
        (SOURCE/'static-audit.json').write_text(json.dumps(dict(check='Asset parsing and offline idle skinning; no C++ build/game run',characters=report),ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report))
    finally:
        bpy.context.window.scene=source_scene
        bpy.data.scenes.remove(scene)
        bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)

if __name__=='__main__':run()
